from contextlib import contextmanager
from datetime import datetime, timezone
import json
import uuid

import psycopg
from psycopg.rows import dict_row

import config
from notifications import send_scrape_completed_slack
from scraper.text_utils import city_name_to_slug

RESTAURANT_MAX_LENGTHS = {
    "zomato_id": 64,
    "url": 500,
    "name": 255,
    "mobile_number": 120,
    "cost_for_one": 120,
    "distance": 64,
    "rating_subtitle": 120,
    "image_url": 600,
}

RESTAURANT_UPDATABLE_FIELDS = (
    "zomato_id",
    "url",
    "name",
    "lat",
    "long",
    "address",
    "mobile_number",
    "cuisines",
    "dining_rating",
    "delivery_rating",
    "dining_rating_count",
    "delivery_rating_count",
    "cost_for_one",
    "distance",
    "rating_subtitle",
    "image_url",
)

REVIEW_MAX_LENGTHS = {
    "review_id": 64,
    "name": 255,
    "reviewer_id": 64,
    "reviewer_profile": 500,
    "review_time_stamp": 120,
    "review_url": 500,
}


def _clip(value, max_len):
    if value is None:
        return ""
    text = str(value)
    return text[:max_len] if max_len else text


def _format_error_message(exc_or_message):
    if isinstance(exc_or_message, BaseException):
        msg = str(exc_or_message).strip()
        formatted = f"{type(exc_or_message).__name__}: {msg}" if msg else repr(exc_or_message)
    else:
        formatted = str(exc_or_message or "").strip() or "Unknown worker error"
    return formatted[:2000]


def _as_uuid(val):
    return val if isinstance(val, uuid.UUID) else uuid.UUID(str(val))


def _utc_now():
    return datetime.now(timezone.utc)


class WorkerDatabase:
    """Direct PostgreSQL persistence layer for the standalone worker (no Django)."""

    @contextmanager
    def _transaction(self):
        conn = psycopg.connect(
            dbname=config.POSTGRES_DB,
            user=config.POSTGRES_USER,
            password=config.POSTGRES_PASSWORD,
            host=config.POSTGRES_HOST,
            port=config.POSTGRES_PORT,
            row_factory=dict_row,
        )
        try:
            with conn.cursor() as cur:
                yield cur
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _fetchone(cur, query, params=()):
        cur.execute(query, params)
        return cur.fetchone()

    @staticmethod
    def _fetchall(cur, query, params=()):
        cur.execute(query, params)
        return cur.fetchall()

    def _is_job_terminated_cur(self, cur, scrap_uuid):
        return (
            self._fetchone(
                cur,
                "SELECT 1 FROM scraper_app_scrapejob WHERE scrap_uuid = %s AND status = %s",
                (_as_uuid(scrap_uuid), "terminated"),
            )
            is not None
        )

    def is_job_terminated(self, scrap_uuid):
        with self._transaction() as cur:
            return self._is_job_terminated_cur(cur, scrap_uuid)

    @staticmethod
    def _reset_task_if_terminated(cur, task_row):
        if not task_row["completed"] and task_row["status"] != "pending":
            cur.execute(
                "UPDATE scraper_app_scrapetask SET status = %s WHERE task_uuid = %s",
                ("pending", _as_uuid(task_row["task_uuid"])),
            )
        return {"terminated": True, "status": "terminated"}

    def _get_task_context_cur(self, cur, task_uuid):
        return self._fetchone(
            cur,
            """
            SELECT
                t.task_uuid,
                t.task_type,
                t.scrape_uuid,
                t.restaurant_uuid,
                t.status,
                t.retry_count,
                t.details_completed,
                t.completed,
                t.start_timing,
                j.location AS job_location,
                j.status AS job_status,
                r.zomato_id,
                r.url,
                r.name,
                r.lat,
                r.long,
                r.address,
                r.mobile_number,
                r.cuisines,
                r.dining_rating,
                r.delivery_rating,
                r.dining_rating_count,
                r.delivery_rating_count,
                r.cost_for_one,
                r.distance,
                r.rating_subtitle,
                r.image_url,
                r.reviews_collected
            FROM scraper_app_scrapetask t
            JOIN scraper_app_scrapejob j ON j.scrap_uuid = t.scrape_uuid
            JOIN scraper_app_scraperestaurant r ON r.restaurant_uuid = t.restaurant_uuid
            WHERE t.task_uuid = %s
            """,
            (_as_uuid(task_uuid),),
        )

    def start_task(self, task_uuid):
        with self._transaction() as cur:
            ctx = self._get_task_context_cur(cur, task_uuid)
            if not ctx:
                raise ValueError(f"ScrapeTask not found: {task_uuid}")

            if ctx["job_status"] == "terminated":
                return self._reset_task_if_terminated(cur, ctx)

            now = _utc_now()
            cur.execute(
                """
                UPDATE scraper_app_scrapetask
                SET status = %s,
                    completed = %s,
                    start_timing = COALESCE(start_timing, %s),
                    scrape_time = %s
                WHERE task_uuid = %s
                """,
                ("processing", False, now, now, _as_uuid(task_uuid)),
            )

            return {
                "terminated": False,
                "task_uuid": str(ctx["task_uuid"]),
                "scrap_uuid": str(ctx["scrape_uuid"]),
                "restaurant_uuid": str(ctx["restaurant_uuid"]),
                "url": ctx["url"],
                "city_slug": city_name_to_slug(ctx["job_location"]),
                "name": ctx["name"] or "",
                "zomato_id": ctx["zomato_id"] or "",
                "existing_defaults": {
                    "name": ctx["name"] or "",
                    "lat": ctx["lat"],
                    "long": ctx["long"],
                    "address": ctx["address"] or "",
                    "mobile_number": ctx["mobile_number"] or "",
                    "cuisines": ctx["cuisines"] or "",
                    "dining_rating": ctx["dining_rating"],
                    "delivery_rating": ctx["delivery_rating"],
                    "dining_rating_count": ctx["dining_rating_count"],
                    "delivery_rating_count": ctx["delivery_rating_count"],
                    "cost_for_one": ctx["cost_for_one"] or "",
                    "distance": ctx["distance"] or "",
                    "rating_subtitle": ctx["rating_subtitle"] or "",
                    "image_url": ctx["image_url"] or "",
                },
            }

    def _merge_duplicate_restaurant_cur(self, cur, scrape_uuid, old_rest_uuid, dup_rest_uuid, active_task):
        scrape_db = _as_uuid(scrape_uuid)
        old_db = _as_uuid(old_rest_uuid)
        dup_db = _as_uuid(dup_rest_uuid)
        active_task_db = _as_uuid(active_task["task_uuid"])

        existing_dup_task = self._fetchone(
            cur,
            """
            SELECT task_uuid, completed
            FROM scraper_app_scrapetask
            WHERE scrape_uuid = %s AND restaurant_uuid = %s AND task_type = %s AND task_uuid <> %s
            """,
            (scrape_db, dup_db, active_task["task_type"], active_task_db),
        )

        cur.execute(
            """
            DELETE FROM scraper_app_scrapereview
            WHERE scrape_uuid = %s
              AND restaurant_uuid = %s
              AND review_id IN (
                  SELECT review_id
                  FROM scraper_app_scrapereview
                  WHERE scrape_uuid = %s AND restaurant_uuid = %s
              )
            """,
            (scrape_db, old_db, scrape_db, dup_db),
        )
        cur.execute(
            "UPDATE scraper_app_scrapereview SET restaurant_uuid = %s WHERE restaurant_uuid = %s",
            (dup_db, old_db),
        )

        if existing_dup_task and existing_dup_task["completed"]:
            count_row = self._fetchone(
                cur,
                "SELECT COUNT(*) AS cnt FROM scraper_app_scrapereview WHERE scrape_uuid = %s AND restaurant_uuid = %s",
                (scrape_db, dup_db),
            )
            cur.execute(
                "UPDATE scraper_app_scraperestaurant SET reviews_collected = %s WHERE restaurant_uuid = %s",
                (int(count_row["cnt"]), dup_db),
            )
            cur.execute("DELETE FROM scraper_app_scrapetask WHERE restaurant_uuid = %s", (old_db,))
            cur.execute("DELETE FROM scraper_app_scraperestaurant WHERE restaurant_uuid = %s", (old_db,))
            return dup_rest_uuid, True

        if existing_dup_task:
            cur.execute(
                "DELETE FROM scraper_app_scrapetask WHERE task_uuid = %s",
                (_as_uuid(existing_dup_task["task_uuid"]),),
            )

        cur.execute(
            "UPDATE scraper_app_scrapetask SET restaurant_uuid = %s WHERE task_uuid = %s",
            (dup_db, active_task_db),
        )

        other_tasks = self._fetchall(
            cur,
            """
            SELECT task_uuid, task_type, status, completed, completed_timing
            FROM scraper_app_scrapetask
            WHERE restaurant_uuid = %s AND task_uuid <> %s
            """,
            (old_db, active_task_db),
        )
        for other in other_tasks:
            other_db = _as_uuid(other["task_uuid"])
            existing = self._fetchone(
                cur,
                """
                SELECT task_uuid, completed
                FROM scraper_app_scrapetask
                WHERE scrape_uuid = %s AND restaurant_uuid = %s AND task_type = %s
                """,
                (scrape_db, dup_db, other["task_type"]),
            )
            if existing:
                if other["completed"] and not existing["completed"]:
                    cur.execute(
                        """
                        UPDATE scraper_app_scrapetask
                        SET completed = %s, status = %s, completed_timing = %s
                        WHERE task_uuid = %s
                        """,
                        (True, other["status"], other["completed_timing"], _as_uuid(existing["task_uuid"])),
                    )
                cur.execute("DELETE FROM scraper_app_scrapetask WHERE task_uuid = %s", (other_db,))
            else:
                cur.execute(
                    "UPDATE scraper_app_scrapetask SET restaurant_uuid = %s WHERE task_uuid = %s",
                    (dup_db, other_db),
                )

        cur.execute("DELETE FROM scraper_app_scraperestaurant WHERE restaurant_uuid = %s", (old_db,))
        return dup_rest_uuid, False

    def save_details(self, task_uuid, details_data):
        already_completed = False
        saved_zomato_id = ""

        with self._transaction() as cur:
            ctx = self._get_task_context_cur(cur, task_uuid)
            if not ctx:
                raise ValueError(f"ScrapeTask not found: {task_uuid}")

            scrap_uuid = ctx["scrape_uuid"]
            if self._is_job_terminated_cur(cur, scrap_uuid):
                return self._reset_task_if_terminated(cur, ctx)

            target_rest_uuid = ctx["restaurant_uuid"]
            zomato_id = _clip(details_data.get("zomato_id"), RESTAURANT_MAX_LENGTHS["zomato_id"])
            if zomato_id:
                dup = self._fetchone(
                    cur,
                    """
                    SELECT restaurant_uuid
                    FROM scraper_app_scraperestaurant
                    WHERE scrape_uuid = %s AND zomato_id = %s AND restaurant_uuid <> %s
                    """,
                    (_as_uuid(scrap_uuid), zomato_id, _as_uuid(target_rest_uuid)),
                )
                if dup:
                    target_rest_uuid, already_completed = self._merge_duplicate_restaurant_cur(
                        cur,
                        scrap_uuid,
                        target_rest_uuid,
                        dup["restaurant_uuid"],
                        ctx,
                    )

            now = _utc_now()
            set_clauses = []
            params = []
            for field in RESTAURANT_UPDATABLE_FIELDS:
                val = details_data.get(field)
                if val is None:
                    continue
                if field in RESTAURANT_MAX_LENGTHS:
                    val = _clip(val, RESTAURANT_MAX_LENGTHS[field])
                set_clauses.append(f"{field} = %s")
                params.append(val)

            set_clauses.append("scrape_time = %s")
            params.append(now)
            params.append(_as_uuid(target_rest_uuid))

            cur.execute(
                f"UPDATE scraper_app_scraperestaurant SET {', '.join(set_clauses)} WHERE restaurant_uuid = %s",
                tuple(params),
            )

            if not already_completed:
                cur.execute(
                    """
                    UPDATE scraper_app_scrapetask
                    SET details_completed = %s, scrape_time = %s
                    WHERE task_uuid = %s
                    """,
                    (True, now, _as_uuid(task_uuid)),
                )

            saved_zomato_id = zomato_id or ctx["zomato_id"] or ""
            slack_job, slack_summary = self._refresh_job_totals_cur(cur, scrap_uuid)

        if slack_job is not None:
            send_scrape_completed_slack(slack_job, failure_summary=slack_summary)

        return {
            "terminated": False,
            "already_completed": already_completed,
            "restaurant_uuid": str(target_rest_uuid),
            "zomato_id": saved_zomato_id,
        }

    def save_reviews_batch(self, task_uuid, reviews_batch):
        slack_job = None
        slack_summary = None
        actual_count = 0

        with self._transaction() as cur:
            ctx = self._get_task_context_cur(cur, task_uuid)
            if not ctx:
                raise ValueError(f"ScrapeTask not found: {task_uuid}")

            scrap_uuid = ctx["scrape_uuid"]
            rest_uuid = ctx["restaurant_uuid"]
            if self._is_job_terminated_cur(cur, scrap_uuid):
                return self._reset_task_if_terminated(cur, ctx)

            scrape_db = _as_uuid(scrap_uuid)
            rest_db = _as_uuid(rest_uuid)
            batch_ts = _utc_now()

            clean_items = []
            review_ids = []
            for item in reviews_batch or []:
                rid = _clip(item.get("review_id"), REVIEW_MAX_LENGTHS["review_id"])
                if not rid:
                    continue
                clean_items.append((rid, item))
                review_ids.append(rid)

            existing_map = {}
            if review_ids:
                rows = self._fetchall(
                    cur,
                    """
                    SELECT review_uuid, review_id
                    FROM scraper_app_scrapereview
                    WHERE scrape_uuid = %s AND restaurant_uuid = %s AND review_id = ANY(%s)
                    """,
                    (scrape_db, rest_db, review_ids),
                )
                existing_map = {r["review_id"]: r["review_uuid"] for r in rows}

            for rid, item in clean_items:
                name = _clip(item.get("name") or "", REVIEW_MAX_LENGTHS["name"])
                reviewer_id = _clip(item.get("reviewer_id") or "", REVIEW_MAX_LENGTHS["reviewer_id"])
                reviewer_profile = _clip(item.get("reviewer_profile") or "", REVIEW_MAX_LENGTHS["reviewer_profile"])
                rating = item.get("rating")
                review_text = item.get("review_text") or ""
                review_time_stamp = _clip(
                    item.get("review_time_stamp") or "", REVIEW_MAX_LENGTHS["review_time_stamp"]
                )
                review_url = _clip(item.get("review_url") or "", REVIEW_MAX_LENGTHS["review_url"])

                existing_uuid = existing_map.get(rid)
                if existing_uuid is not None:
                    cur.execute(
                        """
                        UPDATE scraper_app_scrapereview
                        SET name = %s,
                            reviewer_id = %s,
                            reviewer_profile = %s,
                            rating = %s,
                            review_text = %s,
                            review_time_stamp = %s,
                            review_url = %s,
                            scrape_time = %s
                        WHERE review_uuid = %s
                        """,
                        (
                            name,
                            reviewer_id,
                            reviewer_profile,
                            rating,
                            review_text,
                            review_time_stamp,
                            review_url,
                            batch_ts,
                            _as_uuid(existing_uuid),
                        ),
                    )
                else:
                    new_rev_uuid = uuid.uuid4()
                    cur.execute(
                        """
                        INSERT INTO scraper_app_scrapereview (
                            review_uuid, review_id, name, reviewer_id, reviewer_profile,
                            rating, review_text, review_time_stamp, review_url,
                            scrape_time, scrape_uuid, restaurant_uuid
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """,
                        (
                            new_rev_uuid,
                            rid,
                            name,
                            reviewer_id,
                            reviewer_profile,
                            rating,
                            review_text,
                            review_time_stamp,
                            review_url,
                            batch_ts,
                            scrape_db,
                            rest_db,
                        ),
                    )
                    existing_map[rid] = new_rev_uuid

            count_row = self._fetchone(
                cur,
                "SELECT COUNT(*) AS cnt FROM scraper_app_scrapereview WHERE scrape_uuid = %s AND restaurant_uuid = %s",
                (scrape_db, rest_db),
            )
            actual_count = int(count_row["cnt"])

            cur.execute(
                "UPDATE scraper_app_scraperestaurant SET reviews_collected = %s, scrape_time = %s WHERE restaurant_uuid = %s",
                (actual_count, batch_ts, rest_db),
            )
            cur.execute(
                "UPDATE scraper_app_scrapetask SET scrape_time = %s WHERE task_uuid = %s",
                (batch_ts, _as_uuid(task_uuid)),
            )

            slack_job, slack_summary = self._refresh_job_totals_cur(cur, scrap_uuid)

        if slack_job is not None:
            send_scrape_completed_slack(slack_job, failure_summary=slack_summary)

        return {"terminated": False, "reviews_collected": actual_count}

    def complete_task(self, task_uuid):
        slack_job = None
        slack_summary = None
        reviews_collected = 0

        with self._transaction() as cur:
            ctx = self._get_task_context_cur(cur, task_uuid)
            if not ctx:
                raise ValueError(f"ScrapeTask not found: {task_uuid}")

            scrap_uuid = ctx["scrape_uuid"]
            if self._is_job_terminated_cur(cur, scrap_uuid):
                return self._reset_task_if_terminated(cur, ctx)

            done_ts = _utc_now()
            cur.execute(
                """
                UPDATE scraper_app_scrapetask
                SET status = %s,
                    completed = %s,
                    details_completed = %s,
                    error_message = %s,
                    completed_timing = %s,
                    scrape_time = %s
                WHERE task_uuid = %s
                """,
                ("completed", True, True, "", done_ts, done_ts, _as_uuid(task_uuid)),
            )
            reviews_collected = int(ctx["reviews_collected"] or 0)
            slack_job, slack_summary = self._refresh_job_totals_cur(cur, scrap_uuid)

        if slack_job is not None:
            send_scrape_completed_slack(slack_job, failure_summary=slack_summary)

        return {"terminated": False, "status": "completed", "reviews_collected": reviews_collected}

    def _get_effective_max_retries_cur(self, cur):
        try:
            row = self._fetchone(
                cur,
                """
                SELECT kwargs
                FROM django_celery_beat_periodictask
                WHERE task IN (%s, %s, %s) AND enabled = %s
                LIMIT 1
                """,
                (
                    "scraper_app.producers.scheduler.retry_failed_scrape_tasks",
                    "scraper_app.workers.scheduler.retry_failed_scrape_tasks",
                    "retry_failed_tasks",
                    True,
                ),
            )
            if row and row.get("kwargs"):
                parsed = json.loads(row["kwargs"])
                if isinstance(parsed, dict) and parsed.get("max_retries") is not None:
                    return int(parsed["max_retries"])
        except Exception:
            pass
        return int(config.SCRAPER_MAX_TASK_RETRIES)

    def fail_task(self, task_uuid, error_message, stage=""):
        slack_job = None
        slack_summary = None
        new_status = "failed"

        with self._transaction() as cur:
            ctx = self._get_task_context_cur(cur, task_uuid)
            if not ctx:
                raise ValueError(f"ScrapeTask not found: {task_uuid}")

            scrap_uuid = ctx["scrape_uuid"]
            if self._is_job_terminated_cur(cur, scrap_uuid):
                return self._reset_task_if_terminated(cur, ctx)

            max_retries = self._get_effective_max_retries_cur(cur)
            new_status = "permanently_failed" if int(ctx["retry_count"]) >= max_retries else "failed"
            details_completed = bool(ctx["details_completed"])
            if stage == "reviews":
                details_completed = True
            elif stage == "details":
                details_completed = False

            now = _utc_now()
            cur.execute(
                """
                UPDATE scraper_app_scrapetask
                SET status = %s,
                    completed = %s,
                    details_completed = %s,
                    error_message = %s,
                    scrape_time = %s
                WHERE task_uuid = %s
                """,
                (
                    new_status,
                    False,
                    details_completed,
                    _format_error_message(error_message),
                    now,
                    _as_uuid(task_uuid),
                ),
            )
            slack_job, slack_summary = self._refresh_job_totals_cur(cur, scrap_uuid)

        if slack_job is not None:
            send_scrape_completed_slack(slack_job, failure_summary=slack_summary)

        return {"terminated": False, "status": new_status}

    def _get_job_failure_summary_cur(self, cur, scrap_uuid):
        rows = self._fetchall(
            cur,
            """
            SELECT
                t.task_uuid,
                t.task_type,
                t.details_completed,
                t.restaurant_uuid,
                t.retry_count,
                t.error_message,
                r.name AS restaurant_name,
                r.url AS restaurant_url
            FROM scraper_app_scrapetask t
            LEFT JOIN scraper_app_scraperestaurant r ON r.restaurant_uuid = t.restaurant_uuid
            WHERE t.scrape_uuid = %s AND t.status = %s
            ORDER BY t.task_type, r.name, t.task_uuid
            """,
            (_as_uuid(scrap_uuid), "permanently_failed"),
        )
        failed_tasks = []
        details_failed = 0
        reviews_failed = 0
        for row in rows:
            t_type = row["task_type"]
            d_done = bool(row["details_completed"])
            if t_type == "details" or (t_type == "restaurant" and not d_done):
                details_failed += 1
            elif t_type == "reviews" or (t_type == "restaurant" and d_done):
                reviews_failed += 1
            failed_tasks.append(
                {
                    "task_uuid": str(row["task_uuid"]),
                    "task_type": t_type,
                    "restaurant_uuid": str(row["restaurant_uuid"]),
                    "restaurant_name": row.get("restaurant_name") or row.get("restaurant_url") or "",
                    "restaurant_url": row.get("restaurant_url") or "",
                    "retry_count": row["retry_count"],
                    "error_message": row["error_message"] or "",
                }
            )
        return {
            "failed_tasks_count": len(failed_tasks),
            "details_failed_count": details_failed,
            "reviews_failed_count": reviews_failed,
            "failed_tasks": failed_tasks,
        }

    def _refresh_job_totals_cur(self, cur, scrap_uuid):
        scrape_db = _as_uuid(scrap_uuid)
        job = self._fetchone(
            cur,
            """
            SELECT scrap_uuid, location, source_url, status, total_discovered,
                   scrap_start_timing, scrap_complete_timing
            FROM scraper_app_scrapejob
            WHERE scrap_uuid = %s
            """,
            (scrape_db,),
        )
        if not job:
            return None, None

        combined_check = self._fetchone(
            cur,
            "SELECT 1 FROM scraper_app_scrapetask WHERE scrape_uuid = %s AND task_type = %s LIMIT 1",
            (scrape_db, "restaurant"),
        )
        if combined_check is not None:
            comp_row = self._fetchone(
                cur,
                """
                SELECT COUNT(DISTINCT restaurant_uuid) AS cnt
                FROM scraper_app_scrapetask
                WHERE scrape_uuid = %s AND task_type = %s AND status = %s
                """,
                (scrape_db, "restaurant", "completed"),
            )
            completed_restaurants = int(comp_row["cnt"])
        else:
            comp_row = self._fetchone(
                cur,
                """
                SELECT COUNT(DISTINCT r.restaurant_uuid) AS cnt
                FROM scraper_app_scraperestaurant r
                JOIN scraper_app_scrapetask td ON td.restaurant_uuid = r.restaurant_uuid
                    AND td.task_type = %s AND td.status = %s
                JOIN scraper_app_scrapetask tr ON tr.restaurant_uuid = r.restaurant_uuid
                    AND tr.task_type = %s AND tr.status = %s
                WHERE r.scrape_uuid = %s
                """,
                ("details", "completed", "reviews", "completed", scrape_db),
            )
            completed_restaurants = int(comp_row["cnt"])

        rev_row = self._fetchone(
            cur,
            "SELECT COALESCE(SUM(reviews_collected), 0) AS total FROM scraper_app_scraperestaurant WHERE scrape_uuid = %s",
            (scrape_db,),
        )
        total_reviews = int(rev_row["total"] or 0)

        counts = self._fetchone(
            cur,
            """
            SELECT
                COUNT(*) AS total_tasks,
                SUM(CASE WHEN status = %s THEN 1 ELSE 0 END) AS completed_tasks,
                SUM(CASE WHEN status = %s THEN 1 ELSE 0 END) AS failed_tasks
            FROM scraper_app_scrapetask
            WHERE scrape_uuid = %s
            """,
            ("completed", "permanently_failed", scrape_db),
        )
        total_tasks = int(counts["total_tasks"] or 0)
        completed_tasks = int(counts["completed_tasks"] or 0)
        failed_tasks = int(counts["failed_tasks"] or 0)

        just_completed = False
        complete_ts = job["scrap_complete_timing"]
        new_status = job["status"]

        if job["status"] not in ("queued", "discovering", "terminated", "completed"):
            unfinished = self._fetchone(
                cur,
                """
                SELECT 1
                FROM scraper_app_scrapetask
                WHERE scrape_uuid = %s AND status NOT IN (%s, %s)
                LIMIT 1
                """,
                (scrape_db, "completed", "permanently_failed"),
            )
            if unfinished is None and int(job["total_discovered"] or 0) > 0:
                new_status = "completed"
                complete_ts = _utc_now()
                just_completed = True

        cur.execute(
            """
            UPDATE scraper_app_scrapejob
            SET total_completed = %s,
                total_reviews = %s,
                total_tasks = %s,
                completed_tasks = %s,
                failed_tasks = %s,
                status = %s,
                scrap_complete_timing = %s
            WHERE scrap_uuid = %s
            """,
            (
                completed_restaurants,
                total_reviews,
                total_tasks,
                completed_tasks,
                failed_tasks,
                new_status,
                complete_ts,
                scrape_db,
            ),
        )

        if not just_completed:
            return None, None

        cur.execute(
            """
            UPDATE scraper_app_scrapejob
            SET last_slack_event = %s
            WHERE scrap_uuid = %s AND last_slack_event <> %s
            """,
            ("completed", scrape_db, "completed"),
        )
        if cur.rowcount == 0:
            return None, None

        updated_job = {
            "scrap_uuid": str(job["scrap_uuid"]),
            "location": job["location"],
            "source_url": job["source_url"],
            "total_discovered": job["total_discovered"],
            "total_completed": completed_restaurants,
            "total_reviews": total_reviews,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "failed_tasks": failed_tasks,
            "scrap_start_timing": job["scrap_start_timing"],
            "scrap_complete_timing": complete_ts,
        }
        return updated_job, self._get_job_failure_summary_cur(cur, scrap_uuid)
