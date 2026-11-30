import traceback

from backend.services import users


def handler(event, context):
    """Cognito PostConfirmation: assign group from signup choice. ADMIN can never be self-selected."""
    try:
        a = event["request"]["userAttributes"]
        role = a.get("custom:requested_role")
        role = role if role in ("STUDENT", "FACULTY") else "STUDENT"
        uid = a["sub"]
        users.cognito().admin_add_user_to_group(UserPoolId=event["userPoolId"], Username=event["userName"],
                                                GroupName=role)
        users.create_profile(uid, a.get("email", ""), role)
    except Exception:
        print(traceback.format_exc())  # never block signup; API falls back to STUDENT + lazy profile
    return event
