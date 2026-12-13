from django.db import migrations, models


def require_existing_emails(apps, schema_editor):
    ApplicationUser = apps.get_model("authentication", "ApplicationUser")
    missing_count = ApplicationUser.objects.using(schema_editor.connection.alias).filter(
        models.Q(email__isnull=True) | models.Q(email="")
    ).count()
    if missing_count:
        raise RuntimeError(
            f"{missing_count} account(s) have no email address. Add a valid email to each "
            "account or remove those accounts before applying this migration."
        )


class Migration(migrations.Migration):
    dependencies = [
        ("authentication", "0005_alter_applicationuser_email"),
    ]

    operations = [
        migrations.RunPython(require_existing_emails, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="applicationuser",
            name="email",
            field=models.EmailField(max_length=254, unique=True),
        ),
    ]
