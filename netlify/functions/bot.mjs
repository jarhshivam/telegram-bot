// Netlify Function (Node.js ESM) - Telegram Bot Webhook Handler
// Note: Netlify Functions have a 10s timeout on free plans and do not include yt-dlp/ffmpeg or persistent SQLite.

const BOT_TOKEN =
  (typeof Netlify !== "undefined" && Netlify.env?.get("BOT_TOKEN")) ||
  process.env.BOT_TOKEN ||
  "9124108346:AAHHQcjK9Cz1iU66dopZFj0iLT7Ry8ekxiU";

const OWNER_ID = 8896659111;
const ADMIN_IDS = [8896659111, 8941719087];
const REQUIRED_GROUP_ID = -1004301291393;
const INVITE_LINK = "https://t.me/+7Z6D1nCW3OE1YzU1";
const DEVELOPER_NAME = "Shivam";

const TG_API = `https://api.telegram.org/bot${BOT_TOKEN}`;

async function tgCall(method, payload) {
  const res = await fetch(`${TG_API}/${method}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return res.json();
}

async function checkMembership(userId, chatId, messageId = null) {
  if (ADMIN_IDS.includes(userId)) return true;

  try {
    const res = await tgCall("getChatMember", {
      chat_id: REQUIRED_GROUP_ID,
      user_id: userId,
    });
    if (
      res.ok &&
      ["member", "administrator", "creator"].includes(res.result?.status)
    ) {
      return true;
    }
    if (!res.ok) {
      const desc = (res.description || "").toLowerCase();
      if (
        desc.includes("chat not found") ||
        desc.includes("not a member") ||
        desc.includes("rights")
      ) {
        return true;
      }
    }
  } catch (err) {
    console.error("Membership check error:", err);
  }

  const replyMarkup = {
    inline_keyboard: [
      [{ text: "🔗 Join Required Group", url: INVITE_LINK }],
      [{ text: "🔄 Check Membership", callback_data: "check_sub" }],
    ],
  };

  const text =
    `⚠️ **Access Denied!**\n\n` +
    `You must join our official group before you can download any videos or files.\n\n` +
    `👉 Join the group using the button below, then click **Check Membership**.\n\n` +
    `👨💻 **Developer:** ${DEVELOPER_NAME}`;

  if (messageId) {
    await tgCall("editMessageText", {
      chat_id: chatId,
      message_id: messageId,
      text,
      reply_markup: replyMarkup,
      parse_mode: "Markdown",
    });
  } else {
    await tgCall("sendMessage", {
      chat_id: chatId,
      text,
      reply_markup: replyMarkup,
      parse_mode: "Markdown",
    });
  }
  return false;
}

function getAdminPortalPayload() {
  return {
    text:
      `🎛️ **ADMIN CONTROL PORTAL (Netlify JS)**\n` +
      `━━━━━━━━━━━━━━━━━━━━\n` +
      `👑 **Owner ID:** \`${OWNER_ID}\`\n` +
      `🤖 **Runtime:** \`Netlify Functions (Node.js)\`\n` +
      `━━━━━━━━━━━━━━━━━━━━\n` +
      `Select an action below:`,
    reply_markup: {
      inline_keyboard: [
        [
          { text: "📊 Runtime Info", callback_data: "admin_info" },
          { text: "🔄 Refresh", callback_data: "admin_refresh" },
        ],
      ],
    },
    parse_mode: "Markdown",
  };
}

async function handleTextMessage(message) {
  const chatId = message.chat.id;
  const userId = message.from?.id;
  const text = (message.text || "").trim();

  if (text.startsWith("/start")) {
    if (!(await checkMembership(userId, chatId))) return;
    await tgCall("sendMessage", {
      chat_id: chatId,
      text:
        `👋 **Welcome to the Universal Video Downloader Bot!**\n\n` +
        `Send me a direct video link (\`.mp4\`, \`.webm\`, etc.) to send it instantly!\n\n` +
        `👨💻 **Developer:** ${DEVELOPER_NAME}`,
      parse_mode: "Markdown",
    });
    return;
  }

  if (text.startsWith("/help")) {
    if (!(await checkMembership(userId, chatId))) return;
    await tgCall("sendMessage", {
      chat_id: chatId,
      text:
        `💡 **How to use:**\nSend any direct public video URL starting with \`http://\` or \`https://\`.\n\n` +
        `👨💻 **Developer:** ${DEVELOPER_NAME}`,
      parse_mode: "Markdown",
    });
    return;
  }

  if (
    text.startsWith("/admin") ||
    text.startsWith("/panel") ||
    text.startsWith("/portal")
  ) {
    if (!ADMIN_IDS.includes(userId)) {
      await tgCall("sendMessage", {
        chat_id: chatId,
        text: "⛔ You are not authorized to use the admin portal.",
      });
      return;
    }
    await tgCall("sendMessage", {
      chat_id: chatId,
      ...getAdminPortalPayload(),
    });
    return;
  }

  if (!(await checkMembership(userId, chatId))) return;

  if (!text.startsWith("http://") && !text.startsWith("https://")) {
    await tgCall("sendMessage", {
      chat_id: chatId,
      text: "❌ Please send a valid video URL starting with http:// or https://",
    });
    return;
  }

  const statusRes = await tgCall("sendMessage", {
    chat_id: chatId,
    text: "⏳ **Processing your link...** Please wait.",
    parse_mode: "Markdown",
  });
  const statusMsgId = statusRes.result?.message_id;

  const cleanPath = text.split("?")[0].toLowerCase();
  const isDirectVideo = [".mp4", ".mov", ".webm", ".mkv"].some((ext) =>
    cleanPath.endsWith(ext)
  );

  if (isDirectVideo) {
    const sendRes = await tgCall("sendVideo", {
      chat_id: chatId,
      video: text,
      supports_streaming: true,
    });
    if (sendRes.ok && statusMsgId) {
      await tgCall("deleteMessage", {
        chat_id: chatId,
        message_id: statusMsgId,
      });
      return;
    }
  }

  if (statusMsgId) {
    await tgCall("editMessageText", {
      chat_id: chatId,
      message_id: statusMsgId,
      text:
        `⚠️ **Netlify Serverless Runtime Limitation**\n\n` +
        `Netlify Functions (Node.js) do not include \`yt-dlp\` or \`ffmpeg\` and have a 10-second timeout.\n` +
        `Direct \`.mp4\` URLs are supported here; for YouTube Shorts, Instagram Reels, and TeraBox, use the Python worker (\`bot.py\`).\n\n` +
        `👨💻 **Developer:** ${DEVELOPER_NAME}`,
      parse_mode: "Markdown",
    });
  }
}

async function handleCallbackQuery(query) {
  const chatId = query.message?.chat?.id;
  const messageId = query.message?.message_id;
  const userId = query.from?.id;
  const data = query.data;

  await tgCall("answerCallbackQuery", { callback_query_id: query.id });

  if (data === "check_sub") {
    if (await checkMembership(userId, chatId, messageId)) {
      await tgCall("editMessageText", {
        chat_id: chatId,
        message_id: messageId,
        text:
          `✅ **Verification Successful!**\n\nYou can now send any video link to start downloading. 🎉\n\n` +
          `👨💻 **Developer:** ${DEVELOPER_NAME}`,
        parse_mode: "Markdown",
      });
    }
    return;
  }

  if (!ADMIN_IDS.includes(userId)) {
    await tgCall("editMessageText", {
      chat_id: chatId,
      message_id: messageId,
      text: "⛔ Access denied.",
    });
    return;
  }

  if (data === "admin_refresh") {
    await tgCall("editMessageText", {
      chat_id: chatId,
      message_id: messageId,
      ...getAdminPortalPayload(),
    });
  } else if (data === "admin_info") {
    await tgCall("editMessageText", {
      chat_id: chatId,
      message_id: messageId,
      text:
        `📊 **Netlify Serverless Info**\n` +
        `━━━━━━━━━━━━━━━━━━━━\n` +
        `• Runtime: Node.js ESM Function\n` +
        `• Timeout: 10s (Free Plan)\n` +
        `• Supported: Commands, Force-Sub, Direct Video URLs`,
      reply_markup: {
        inline_keyboard: [
          [{ text: "🔙 Back", callback_data: "admin_refresh" }],
        ],
      },
      parse_mode: "Markdown",
    });
  }
}

export default async (req) => {
  if (req.method !== "POST") {
    return new Response("Bot is alive on Netlify Functions!", { status: 200 });
  }

  try {
    const update = await req.json();
    if (update.message) {
      await handleTextMessage(update.message);
    } else if (update.callback_query) {
      await handleCallbackQuery(update.callback_query);
    }
    return new Response("OK", { status: 200 });
  } catch (err) {
    console.error("Webhook error:", err);
    return new Response(JSON.stringify({ error: err.message }), {
      status: 500,
      headers: { "Content-Type": "application/json" },
    });
  }
};
