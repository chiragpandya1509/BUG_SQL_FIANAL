from django.db import connection

# def get_user_company_id(user_id):
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             SELECT c.id
#             FROM bugapp_userrole ur
#             JOIN bugapp_position p ON ur.position_id = p.id
#             JOIN bugapp_department d ON p.department_id = d.id
#             JOIN bugapp_company c ON d.company_id = c.id
#             WHERE ur.user_id = %s
#         """, [user_id])
#         result = cursor.fetchone()
#         return result[0] if result else None


def get_user_company_id(user_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT rh.company_id
            FROM bugapp_userrole ur
            JOIN bugapp_rolehierarchy rh ON ur.role_hierarchy_id = rh.id
            WHERE ur.user_id = %s
            LIMIT 1
        """, [user_id])
        result = cursor.fetchone()
        return result[0] if result else None