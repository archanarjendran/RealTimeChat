
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.contrib import messages
from django.contrib.auth.models import User
from django.db.models import Q

from .forms import RegisterForm
from .models import Message


def register_view(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)

        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('dashboard')
    else:
        form = RegisterForm()

    return render(request, 'chat/register.html', {'form': form})


def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)

        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('dashboard')

        messages.error(request, 'Invalid username or password.')
    else:
        form = AuthenticationForm()

    return render(request, 'chat/login.html', {'form': form})


@login_required
def dashboard(request):
    users = User.objects.exclude(id=request.user.id)

    return render(request, 'chat/dashboard.html', {
        'users': users
    })


@login_required
def private_chat(request, user_id):
    other_user = get_object_or_404(User, id=user_id)

    if other_user == request.user:
        return redirect('dashboard')

    # Mark received messages as read
    Message.objects.filter(
        sender=other_user,
        receiver=request.user,
        is_read=False
    ).update(is_read=True)

    # Handle new message submission
    if request.method == 'POST':
        message_text = request.POST.get('message', '').strip()

        if message_text:
            Message.objects.create(
                sender=request.user,
                receiver=other_user,
                message=message_text
            )

        return redirect('private_chat', user_id=other_user.id)

    # Get conversation messages
    chat_messages = Message.objects.filter(
        Q(sender=request.user, receiver=other_user) |
        Q(sender=other_user, receiver=request.user)
    ).select_related('sender', 'receiver')

    return render(request, 'chat/private_chat.html', {
        'other_user': other_user,
        'chat_messages': chat_messages
    })


def logout_view(request):
    logout(request)
    return redirect('login')
