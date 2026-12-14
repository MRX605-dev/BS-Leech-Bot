<?php
// Load configuration from .env
$env = file_exists(".env") ? parse_ini_file(".env") : [];
$token = getenv("BOT_TOKEN") ?: ($env["BOT_TOKEN"] ?? "");
$admin_id = getenv("ADMIN_ID") ?: ($env["ADMIN_ID"] ?? "");
$api = "https://api.telegram.org/bot$token/";

// ---- Functions ----
function sendMessage($chat_id, $text, $buttons = null) {
    global $api;
    $data = ["chat_id" => $chat_id, "text" => $text, "parse_mode" => "HTML"];
    if ($buttons) $data["reply_markup"] = json_encode(["inline_keyboard" => $buttons]);
    $res = file_get_contents($api."sendMessage?".http_build_query($data));
    $res = json_decode($res,true);
    return $res['result']['message_id'] ?? null;
}

function editMessage($chat_id, $msg_id, $text, $buttons=null){
    global $api;
    $data = ["chat_id"=>$chat_id,"message_id"=>$msg_id,"text"=>$text,"parse_mode"=>"HTML"];
    if($buttons) $data["reply_markup"]=json_encode(["inline_keyboard"=>$buttons]);
    file_get_contents($api."editMessageText?".http_build_query($data));
}

function saveUser($user_id) {
    $file = "users.txt";
    $users = file_exists($file) ? file($file, FILE_IGNORE_NEW_LINES) : [];
    if (!in_array($user_id, $users)) {
        file_put_contents($file, $user_id.PHP_EOL, FILE_APPEND);
    }
}

function countUsers() {
    $file = "users.txt";
    if (!file_exists($file)) return 0;
    $users = file($file, FILE_IGNORE_NEW_LINES);
    return count(array_unique($users));
}

$last_update_id = 0;

echo "Bot started and polling...\n";

// Delete any existing webhook to allow polling
file_get_contents($api . "deleteWebhook");

while (true) {
    $updates = file_get_contents($api . "getUpdates?offset=" . ($last_update_id + 1) . "&timeout=30");
    $data = json_decode($updates, true);

    if ($data && isset($data["result"])) {
        foreach ($data["result"] as $update) {
            $last_update_id = $update["update_id"];
            
            $message = $update["message"] ?? null;
            $callback = $update["callback_query"] ?? null;
            $chat_id = $message["chat"]["id"] ?? ($callback["message"]["chat"]["id"] ?? null);
            $text = $message["text"] ?? null;
            $user_id = $message["from"]["id"] ?? ($callback["from"]["id"] ?? null);
            $user_name = $message["from"]["first_name"] ?? ($callback["from"]["first_name"] ?? "User");

            // ---- Start Command ----
            if ($text == "/start") {
                saveUser($user_id);

                $welcome = "✨ <b>Welcome $user_name to 𝗔𝘂𝘁𝗼_𝗥𝗲𝗾𝘂𝗲𝘀𝘁_𝗕𝗼𝘁</b> ✨\n\n".
                           "🚀 Add me to your Group/Channel and I will auto-approve join requests instantly.
✅ Works 24/7 without manual intervention:";

                $buttons = [
                    [["text"=>"📢 Announcements 🌱","url"=>"https://t.me/XRS_BOTS"]],
                    [["text"=>"➕ Add to Group","url"=>"https://t.me/Auto_Request_Accepter_Robot?startgroup=true"]],
                    [["text"=>"📡 Add to Channel","url"=>"https://t.me/Auto_Request_Accepter_Robot?startchannel=true"]],
                    [["text"=>"ℹ️ Help / About","callback_data"=>"help"]]
                ];

                sendMessage($chat_id, $welcome, $buttons);
            }

            // ---- Help / About Callback ----
            if ($callback) {
                $cid = $callback["message"]["chat"]["id"];
                $msg_id = $callback["message"]["message_id"];
                $data = $callback["data"];
                $uname = $callback["from"]["first_name"] ?? "User";

                if ($data=="help") {
                    $help = "ℹ️ <b>𝗛𝗲𝗹𝗽 / 𝗔𝗯𝗼𝘂𝘁</b>\n\n".
                            "🚀 Add me to your Group/Channel and I will auto-approve join requests instantly.\n".
                            "✅ Works 24/7 without manual intervention.\n\n".
                            "💡 Use the buttons in /start to access all features.";
                    
                    $buttons = [[["text"=>"« Back","callback_data"=>"start_menu"]]];
                    editMessage($cid,$msg_id,$help, $buttons);
                }
                
                if ($data=="start_menu") {
                    $welcome = "✨ <b>Welcome $uname to 𝗔𝘂𝘁𝗼_𝗥𝗲𝗾𝘂𝗲𝘀𝘁_𝗕𝗼𝘁</b> ✨\n\n".
                               "🚀 Add me to your Group/Channel and I will auto-approve join requests instantly.
✅ Works 24/7 without manual intervention:";

                    $buttons = [
                        [["text"=>"📢 Announcements 🌱","url"=>"https://t.me/XRS_BOTS"]],
                        [["text"=>"➕ Add to Group","url"=>"https://t.me/Auto_Request_Accepter_Robot?startgroup=true"]],
                        [["text"=>"📡 Add to Channel","url"=>"https://t.me/Auto_Request_Accepter_Robot?startchannel=true"]],
                        [["text"=>"ℹ️ Help / About","callback_data"=>"help"]]
                    ];
                    editMessage($cid,$msg_id,$welcome, $buttons);
                }
            }

            // ---- Admin Commands ----
            if ($user_id == $admin_id && $text) {
                if (strpos($text,"/broadcast")===0) {
                    $msg = trim(str_replace("/broadcast","",$text));
                    if ($msg!="") {
                        $users = file_exists("users.txt") ? file("users.txt", FILE_IGNORE_NEW_LINES) : [];
                        foreach ($users as $u) {
                            sendMessage($u, "📢 <b>Broadcast Message:</b>\n\n".$msg);
                        }
                        sendMessage($chat_id,"✅ Broadcast sent to ".count($users)." users.");
                    }
                } elseif ($text=="/stats") {
                    $count = countUsers();
                    sendMessage($chat_id,"📊 <b>Bot Stats</b>\n👤 Total Users: $count\n✅ Status: Running");
                }
            }

            // ---- Auto Request Accept + Stylish DM with 2 buttons ----
            if (isset($update["chat_join_request"])) {
                $chat_id = $update["chat_join_request"]["chat"]["id"];
                $user_id = $update["chat_join_request"]["from"]["id"];
                $user_name = $update["chat_join_request"]["from"]["first_name"] ?? "User";

                // Approve request
                file_get_contents($api."approveChatJoinRequest?chat_id=$chat_id&user_id=$user_id");

                // Get chat name
                $res = json_decode(file_get_contents($api."getChat?chat_id=$chat_id"),true);
                $chat_name = $res["result"]["title"] ?? "Channel/Group";

                // DM message
                $dm = "👋 Hello <b>$user_name</b>, your request to join <b>$chat_name</b> has been approved!\n".
                      "Send /start to know more.";

                // Inline buttons
                $buttons = [
                    [["text"=>"➕ Add to Group","url"=>"https://t.me/Auto_Request_Accepter_Robot?startgroup=true"]],
                    [["text"=>"📡 Add to Channel","url"=>"https://t.me/Auto_Request_Accepter_Robot?startchannel=true"]]
                ];

                sendMessage($user_id, $dm, $buttons);
            }
        } // end foreach
    } // end if data
    sleep(1);
} // end while
?>