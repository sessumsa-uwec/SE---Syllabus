from django.urls import path
from users import views as user_views
from django.contrib.auth import views as auth_views

urlpatterns = [
    path('register/', user_views.register, name='register'),
    path('profile/', user_views.profile, name='profile'),
    path('login/', auth_views.LoginView.as_view(template_name ='account/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(template_name ='account/logout.html',
                                                 next_page ='login'), name='logout')
]