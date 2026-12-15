
from django.shortcuts import render, redirect
from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from .forms import CustomUserCreationForm


def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('login')
    else:
        form = CustomUserCreationForm()

    return render(request, 'users/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect_user(request.user)

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()

            if user.is_blocked:
                form.add_error(None, 'Your account has been blocked. Please contact the administrator.')

            elif user.role == 'SERVICER' and not user.is_approved:
                form.add_error(None, 'Your provider account is awaiting administrator approval.')

            elif user.is_staff or user.is_superuser:
                login(request, user)
                return redirect('/admin/')

            elif user.role == 'CUSTOMER':
                login(request, user)
                return redirect('customer_dashboard')

            elif user.role == 'SERVICER':
                login(request, user)
                return redirect('servicer_dashboard')

            else:
                form.add_error(None, 'Your account does not have permission to log in.')

    else:
        form = AuthenticationForm(request)

    return render(request, 'users/login.html', {'form': form})


def redirect_user(user):
    if user.is_staff or user.is_superuser:
        return redirect('/admin/')
    elif user.role == 'CUSTOMER':
        return redirect('customer_dashboard')
    elif user.role == 'SERVICER' and user.is_approved and not user.is_blocked:
        return redirect('servicer_dashboard')
    return redirect('login')
