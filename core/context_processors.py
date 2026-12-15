
def role_flags(request):
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return {}
    groups = set(user.groups.values_list("name", flat=True))
    admin = user.is_superuser or "Admin" in groups
    return {
        "can_operate": admin or "Operator" in groups,
        "can_assess": admin or "Assessor" in groups,
        "can_survey": admin or "Surveyor" in groups,
        "can_decide": admin or "Decision Maker" in groups,
        "can_view_applications": admin or bool(groups.intersection({"Operator", "Assessor", "Surveyor", "Decision Maker"})),
        "can_report": admin or bool(groups.intersection({"Operator", "Decision Maker"})),
    }
