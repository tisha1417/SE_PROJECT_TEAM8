from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import render, get_object_or_404

from Communications.models import Message
from Users.models import User


@login_required(login_url='user-login')
def chat_list(request, username=None):
    if 'q' in request.GET and request.GET['q']:
        search = request.GET['q']
        # Only search among users that the logged in user is following
        users = [follow.followee for follow in request.user.followings.filter(followee__username__icontains=search)]

    else:
        messages = Message.not_blocked_messages(request.user).filter(
            Q(sender=request.user) |
            Q(receiver=request.user)
        ).order_by('-timestamp')
        # Only show users that are currently followed
        followings_ids = list(request.user.followings.values_list('followee_id', flat=True))
        users = [
            message.sender if message.sender != request.user else message.receiver
            for message in messages
        ]
        users = [user for user in users if user.id in followings_ids]

    # remove duplicates without changing the order
    interacted_users = []

    for user in users:
        if user.get_context() not in [i['user'] for i in interacted_users]:
            interacted_users.append(
                {
                    'user': user.get_context(),
                    'unviewed_messages': Message.not_blocked_messages(request.user).filter(
                        sender=user, receiver=request.user, viewed=False
                    ).exists()
                }
            )

    context = {
        'logged_user': request.user.get_context(),
        'interacted_users': interacted_users,
        'new_notifications': request.user.get_new_notifications().count()
    }
    if username:
        try:
            selected_user = User.not_blocked_users(logined_user=request.user).get(username=username)
            
            # Only allow chat if following
            if not request.user.followings.filter(followee=selected_user).exists():
                context['selected_user'] = None
                context['error_msg'] = "You must follow this user to chat."
            else:
                Message.objects.filter(
                    sender=selected_user, receiver=request.user, viewed=False
                ).update(viewed=True)
                messages = Message.objects.filter(
                    Q(sender=request.user, receiver=selected_user) |
                    Q(sender=selected_user, receiver=request.user)
                )
                if 'important' in request.GET:
                    messages = messages.filter(priority='important')
                
                messages = messages.order_by('timestamp')
                
                context['selected_user'] = selected_user.get_context(request.user)
                context['messages'] = [
                    message.get_context(request.user)
                    for message in messages
                ]
                context['is_important_view'] = 'important' in request.GET
        except User.DoesNotExist:
            context['selected_user'] = None
        context['selected_user_username'] = username
    return render(
        request=request,
        template_name='chat-list.html',
        context=context
    )


@login_required(login_url='user-login')
def toggle_pin(request, message_id):
    message = get_object_or_404(Message, id=message_id)
    if message.sender == request.user or message.receiver == request.user:
        message.is_pinned = not message.is_pinned
        message.save()
        return JsonResponse({'success': True, 'is_pinned': message.is_pinned})
    return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=403)
