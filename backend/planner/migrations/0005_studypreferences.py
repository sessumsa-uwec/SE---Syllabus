from django.db import migrations, models
import django.db.models.deletion
from django.conf import settings


class Migration(migrations.Migration):
    dependencies = [("planner", "0004_canvasintegration_assignment_source")]

    operations = [
        migrations.CreateModel(
            name="StudyPreferences",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("weekday_start", models.TimeField(default="18:00")),
                ("weekday_end", models.TimeField(default="21:00")),
                ("saturday_start", models.TimeField(default="10:00")),
                ("saturday_end", models.TimeField(default="14:00")),
                ("sunday_start", models.TimeField(default="14:00")),
                ("sunday_end", models.TimeField(default="18:00")),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
