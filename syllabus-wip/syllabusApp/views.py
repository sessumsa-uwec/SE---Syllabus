from django.contrib.auth.decorators import login_required
from django.shortcuts import render

# Create your views here.
#Homepage
@login_required
def home_view(request):
    return render(request, 'pages/home.html')