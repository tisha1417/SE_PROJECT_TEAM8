$(document).ready(
    function () {
        let send_message_form = $('#message-bar')
        let input_message = $('#message-input')
        let message_body = $('#message-body')
        const endpoint = 'ws://' + window.location.host + '/ws/chat/';
        let socket = new WebSocket(endpoint)
        let typingTimeout;

        send_message_form.on('submit', function (e) {
            e.preventDefault()
            let message = input_message.val()
            let username = $(this).data('username')

            if (!message) return;

            if (socket.readyState === WebSocket.OPEN) {
                let data = {
                    'type': 'chat_message',
                    'message': message,
                    'username': username
                }
                socket.send(JSON.stringify(data))
                $(this)[0].reset()
            } else {
                console.error("WebSocket is not open. Ready state: " + socket.readyState);
                // Optionally show a user-friendly error
            }
        })

        input_message.on('input', function() {
            let username = send_message_form.data('username')
            if (socket.readyState === WebSocket.OPEN) {
                socket.send(JSON.stringify({
                    'type': 'typing',
                    'username': username,
                    'is_typing': true
                }))

                clearTimeout(typingTimeout);
                typingTimeout = setTimeout(() => {
                    socket.send(JSON.stringify({
                        'type': 'typing',
                        'username': username,
                        'is_typing': false
                    }))
                }, 3000);
            }
        });

        socket.onopen = async function (e) {
            console.log('WebSocket opened');
        }

        socket.onmessage = async function (e) {
            let data = JSON.parse(e.data)
            if (data.type === 'typing') {
                handleTyping(data)
            } else {
                newMessage(data)
            }
        }

        function handleTyping(data) {
            let otherUsername = send_message_form.data('username')
            if (data.sender_username === otherUsername) {
                if (data.is_typing) {
                    $('#typing-user').text('@' + data.sender_username)
                    $('#typing-indicator').removeClass('hide')
                } else {
                    $('#typing-indicator').addClass('hide')
                }
            }
        }

        function newMessage(data) {
            let message_element;
            let ownUsername = $('#msgs-section').data('own-username')
            let otherUsername = send_message_form.data('username')
            let senderUsername = data['sender']['username']
            let receiverUsername = data['receiver']['username']
            
            let importantClass = data['priority'] === 'important' ? 'important-msg' : '';
            let bubbleClass = data['is_sender'] ? 'secondary-background' : (data['priority'] === 'important' ? 'accent-one-bg' : 'accent-three-bg');
            let pinBtnClass = data['is_pinned'] ? 'pinned' : '';
            let suggestPinUI = data['suggest_pin'] ? '<span class="pin-suggestion" title="Suggested to pin!">💡</span>' : '';

            if (data['is_sender'] === true) {
                message_element = `
                <div class="msg right-msg ${importantClass}" id="msg-${data['id']}" data-id="${data['id']}">
                    <div class="msg-img" style="background-image: url(${data['sender']['avatar']})"></div>
                    <div class="msg-bubble ${bubbleClass} position-rel">
                        <div class="msg-info">
                            <div class="msg-info-name">You</div>
                            <div class="msg-info-time time" data-time="${data['timestamp']}"></div>
                        </div>
                        <div class="msg-text">${data["message"]}</div>
                        <div class="msg-status position-abs" style="bottom: 5px; right: 5px; font-size: 0.8em;">
                            <span class="sent-receipt">✓</span>
                        </div>
                        <div class="msg-actions dis-row gap-5 position-abs" style="top: 5px; right: 5px;">
                            <button class="pin-btn ${pinBtnClass}" data-id="${data['id']}">📌</button>
                        </div>
                    </div>
                </div>`
            }
            else {
                message_element = `
                <div class="msg left-msg ${importantClass}" id="msg-${data['id']}" data-id="${data['id']}">
                    <div class="msg-img" style="background-image: url(${data['sender']['avatar']})"></div>
                    <div class="msg-bubble ${bubbleClass} position-rel">
                        <div class="msg-info">
                            <div class="msg-info-name">@${data["sender"]["username"]}</div>
                            <div class="msg-info-time time" data-time="${data['timestamp']}"></div>
                        </div>
                        <div class="msg-text">${data["message"]}</div>
                        <div class="msg-actions dis-row gap-5 position-abs" style="top: 5px; right: 5px;">
                            ${suggestPinUI}
                            <button class="pin-btn ${pinBtnClass}" data-id="${data['id']}">📌</button>
                        </div>
                    </div>
                </div>`
                
                // Send read receipt if we are on this chat
                if (otherUsername === senderUsername) {
                    socket.send(JSON.stringify({
                        'type': 'read_receipt',
                        'message_id': data['id'],
                        'username': senderUsername
                    }))
                }
            }

            if (
                (otherUsername===senderUsername&&ownUsername===receiverUsername) ||
                (otherUsername===receiverUsername&&ownUsername===senderUsername)
            ){
                message_body.append(message_element)
                $('#no-chat').remove()
                message_body.scrollTop(message_body[0].scrollHeight);
                updateDisplayedTime()
            }

            updateUserToFront(data)
        }

        $(document).on('click', '.pin-btn', function() {
            let btn = $(this)
            let msgId = btn.data('id')
            $.ajax({
                url: `/chat/message/${msgId}/pin/`,
                type: 'GET',
                success: function(response) {
                    if (response.success) {
                        btn.toggleClass('pinned', response.is_pinned)
                    }
                }
            })
        })

        function updateUserToFront(data) {
            let ownUsername = $('#msgs-section').data('own-username')
            let senderUsername = data['sender']['username']
            let userdata = data['sender']
            if (senderUsername === ownUsername){
                userdata = data['receiver']
            }
            let username = userdata['username']
            let userData = $('#chat-user-' + username)

            if (userData.length === 0) {
                userData = `<a href="/chat/${username}/" id="chat-user-${username}">
                    <div class="dis-row gap-10" style="align-items: center">
                        <div class="small-avatar">
                            <img class="avatar" src="${userdata['avatar']}" alt="Avatar">
                        </div>
                        <div class="dis-col just-cent">
                            <div class="fullname text-color">${userdata['fullname']}</div>
                            <div class="username text-color">@${userdata['username']}</div>
                        </div>
                        <span class="badge accent-one-bg ${senderUsername !== ownUsername ? 'showing-badge' : ''}" id="badge-${userdata['username']}"></span>
                    </div>
                </a>`
                $('#chat-users-list').prepend(userData)
                $('.no-chats-available').remove()
            }
            else{
                userData.prependTo('#chat-users-list')
                let badge = $('#badge-' + senderUsername)
                if (senderUsername !== ownUsername && !badge.hasClass('showing-badge')){
                    badge.addClass('showing-badge')
                }
            }
        }

        function updateTimeSince(timeString) {
            const then = new Date(timeString);
            const now = new Date();
            const secondsPast = (now.getTime() - then.getTime()) / 1000;
            const minutesPast = Math.floor(secondsPast / 60);
            const hoursPast = Math.floor(minutesPast / 60);
            const daysPast = Math.floor(hoursPast / 24);

            if (daysPast > 6) {
                const year = then.getFullYear() === now.getFullYear() ? '' : ' ' + then.getFullYear();
                const month = then.toLocaleString('default', {month: 'short'});
                const day = then.getDate();
                return month + ' ' + day + year;
            } else if (daysPast > 0) {
                return daysPast + (daysPast === 1 ? " day" : " days") + " ago";
            } else if (hoursPast > 0) {
                return hoursPast + (hoursPast === 1 ? " hour" : " hours") + " ago";
            } else if (minutesPast > 0) {
                return minutesPast + (minutesPast === 1 ? " minute" : " minutes") + " ago";
            } else {
                return "just now";
            }
        }

        function updateDisplayedTime() {
            $('.time').each(function () {
                const timeString = $(this).data('time');
                if (timeString) {
                    const timeSince = updateTimeSince(timeString);
                    $(this).text(timeSince);
                }
            });
        }

        if (message_body.length > 0){
            message_body.scrollTop(message_body[0].scrollHeight);
        }
        updateDisplayedTime();
        setInterval(updateDisplayedTime, 60000);
    }
)