from django.contrib import admin

from .models import Assignment, CalendarSubscription, PlannerEvent, SyllabusDocument


admin.site.register(Assignment)
admin.site.register(CalendarSubscription)
admin.site.register(SyllabusDocument)
try:
    admin.site.register(PlannerEvent)
except admin.sites.AlreadyRegistered:
    pass
