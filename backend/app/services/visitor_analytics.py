from backend.app.extensions import db
from backend.app.models.models import AppSetting


VISITOR_ANALYTICS_SETTING = "visitor_analytics_enabled"


def is_visitor_analytics_enabled():
    setting = db.session.get(AppSetting, VISITOR_ANALYTICS_SETTING)
    return setting is not None and setting.value == "true"
