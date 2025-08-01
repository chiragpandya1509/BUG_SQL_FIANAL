from django.db import migrations

class Migration(migrations.Migration):
    dependencies = [
        ('bugapp', '0001_initial'),  # Should match the new initial migration
    ]

    operations = [
        migrations.RunSQL(
            """
            ALTER TABLE bugapp_permission
            DROP CONSTRAINT bugapp_permission_codename_key;
            """,
            reverse_sql="""
            ALTER TABLE bugapp_permission
            ADD CONSTRAINT bugapp_permission_codename_key UNIQUE (codename);
            """
        ),
        migrations.RunSQL(
            """
            ALTER TABLE bugapp_permission
            ADD CONSTRAINT bugapp_permission_role_codename_unique
            UNIQUE (role_hierarchy_id, codename);
            """,
            reverse_sql="""
            ALTER TABLE bugapp_permission
            DROP CONSTRAINT bugapp_permission_role_codename_unique;
            """
        ),
    ]