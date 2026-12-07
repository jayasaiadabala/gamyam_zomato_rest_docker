def format_datetime(value):
    """Format a datetime the same way across API payloads and exports."""
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else ""
