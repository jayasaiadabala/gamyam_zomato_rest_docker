def is_admin_user(user):
    return bool(
        user
        and getattr(user, "is_authenticated", False)
        and (user.is_staff or user.is_superuser)
    )


def scope_jobs_for_user(queryset, user):
    if user is None:
        return queryset
    if not getattr(user, "is_authenticated", False):
        return queryset.none()
    if is_admin_user(user):
        return queryset
    return queryset.filter(started_by=user)


def scope_restaurants_for_user(queryset, user):
    if user is None:
        return queryset
    if not getattr(user, "is_authenticated", False):
        return queryset.none()
    if is_admin_user(user):
        return queryset
    return queryset.filter(scrape__started_by=user)


def scope_tasks_for_user(queryset, user):
    if user is None:
        return queryset
    if not getattr(user, "is_authenticated", False):
        return queryset.none()
    if is_admin_user(user):
        return queryset
    return queryset.filter(scrape__started_by=user)


def user_can_access_job(user, job):
    if not job:
        return False
    if user is None:
        return True
    if not getattr(user, "is_authenticated", False):
        return False
    if is_admin_user(user):
        return True
    return job.started_by_id == user.pk
