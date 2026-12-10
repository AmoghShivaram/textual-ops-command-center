def summarize_services(statuses: dict[str, bool]) -> dict:
    up = sum(1 for v in statuses.values() if v)
    return {"total": len(statuses), "up": up, "down": len(statuses) - up}
