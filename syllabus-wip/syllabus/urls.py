from django import template
from django.contrib import admin
from django.urls import path, include
from users import views as user_views
from django.contrib.auth import views as auth_views
from django.shortcuts import redirect

def redirect_to_login(request):
    return redirect('login')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('register/', user_views.register, name='register'),
    path('profile/', user_views.profile, name='profile'),
    path('login/', auth_views.LoginView.as_view(template_name ='account/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(template_name ='account/logout.html',
                                                 next_page ='login'), name='logout'),
    path('', redirect_to_login, name='redirect-login'),
    path('syllabusApp/', include('syllabusApp.urls'))
]

