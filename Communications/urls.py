from django.urls import path

from . import views

urlpatterns = [
    path('', views.chat_list, name='chat-list'),
    path('<str:username>/', views.chat_list, name='chat-room'),
    path('message/<int:message_id>/pin/', views.toggle_pin, name='toggle-pin'),
]
