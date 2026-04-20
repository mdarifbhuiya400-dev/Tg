import os
import threading
import time
import logging
import telebot
from telebot.types import ReplyKeyboardMarkup

logging.basicConfig(
    format='%(asctime)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TOKEN   = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")

if not TOKEN:
    raise ValueError("TELEGRAM_BOT_TOKEN environment variable is not set")

bot = telebot.TeleBot(TOKEN)

users     = {}
wallet    = {}
ref_count = {}

# সিগন্যাল ক্যাশ (৬০ সেকেন্ড)
_cache = {"signal": None, "chart": None, "time": 0}
CACHE_TTL = 60

# ─────────────────────────────────────────────
#  সিগন্যাল ও চার্ট ফেচ
# ─────────────────────────────────────────────
def get_signal_and_chart(fresh=False):
    """সিগন্যাল এবং চার্ট বাইটস রিটার্ন করে (ক্যাশ সহ)"""
    now = time.time()
    if not fresh and _cache["signal"] and (now - _cache["time"]) < CACHE_TTL:
        return _cache["signal"], _cache["chart"]
    try:
        from signal_engine import get_best_signal, generate_chart
        signal = get_best_signal()
        chart  = generate_chart(signal) if signal else None
        if signal:
            _cache["signal"] = signal
            _cache["chart"]  = chart
            _cache["time"]   = now
        return signal, chart
    except Exception as e:
        logger.error(f"সিগন্যাল/চার্ট ফেচ ত্রুটি: {e}")
        return None, None

def send_signal_with_chart(chat_id, signal, chart):
    """সুন্দর সিগন্যাল টেক্সট + চার্ট ইমেজ পাঠায়"""
    from signal_engine import format_signal_message
    text = format_signal_message(signal)
    if chart:
        bot.send_photo(chat_id, photo=chart, caption=text, parse_mode="Markdown")
    else:
        bot.send_message(chat_id, text, parse_mode="Markdown")

# ─────────────────────────────────────────────
#  মেনু
# ─────────────────────────────────────────────
def main_menu():
    m = ReplyKeyboardMarkup(resize_keyboard=True)
    m.row("📊 সিগন্যাল জেনারেটর", "📈 লাইভ রেজাল্ট")
    m.row("💰 মানি ম্যানেজমেন্ট")
    m.row("👥 রেফারেল ও আয়")
    m.row("🏆 VIP গ্রুপ", "📞 সাপোর্ট")
    return m

def referral_menu():
    m = ReplyKeyboardMarkup(resize_keyboard=True)
    m.row("🔗 আমার রেফারেল লিংক")
    m.row("👥 মোট রেফারেল", "💰 আমার ওয়ালেট")
    m.row("📤 উইথড্র", "💳 উইথড্র মেথড")
    m.row("🎁 বোনাস", "📜 নিয়মাবলী")
    m.row("🔙 ফিরে যান")
    return m

# ─────────────────────────────────────────────
#  /start
# ─────────────────────────────────────────────
@bot.message_handler(commands=['start'])
def start(message):
    uid  = str(message.chat.id)
    name = message.from_user.first_name or message.from_user.username or "ট্রেডার"

    args = message.text.split()
    if len(args) > 1:
        ref_id = args[1]
        if ref_id != uid and ref_id in users and uid not in users:
            ref_count[ref_id] = ref_count.get(ref_id, 0) + 1
            wallet[ref_id]    = wallet.get(ref_id, 0) + 2
            try:
                bot.send_message(int(ref_id),
                    f"🎉 *নতুন রেফারেল!*\n"
                    f"✅ {name} আপনার লিংক দিয়ে যোগ দিয়েছেন\n"
                    f"💰 ওয়ালেটে +২ BDT যোগ হয়েছে!",
                    parse_mode="Markdown")
            except Exception:
                pass

    if uid not in users:
        users[uid]     = name
        wallet[uid]    = 0
        ref_count[uid] = 0

    bot.send_message(
        message.chat.id,
        f"🔥 *PRO SIGNAL BOT-এ স্বাগতম, {name}!*\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📊 রিয়েল মার্কেট + OTC সিগন্যাল\n"
        f"🎯 RSI + MACD + Bollinger Bands\n"
        f"💹 পেআউট: ৯০% ~ ৯২%\n"
        f"⚡ তাৎক্ষণিক চার্ট বিশ্লেষণ\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"নিচের মেনু থেকে শুরু করুন 👇",
        reply_markup=main_menu(),
        parse_mode="Markdown"
    )

# ─────────────────────────────────────────────
#  মেসেজ হ্যান্ডলার
# ─────────────────────────────────────────────
@bot.message_handler(func=lambda m: True)
def handler(message):
    text = message.text
    uid  = str(message.chat.id)
    name = message.from_user.first_name or "ট্রেডার"

    if uid not in users:
        users[uid]     = name
        wallet[uid]    = 0
        ref_count[uid] = 0

    # ───── সিগন্যাল জেনারেটর ─────
    if text == "📊 সিগন্যাল জেনারেটর":
        wait_msg = bot.send_message(
            message.chat.id,
            "⏳ *মার্কেট স্ক্যান করা হচ্ছে...*\n\n"
            "🔍 রিয়েল + OTC মার্কেট বিশ্লেষণ চলছে\n"
            "📊 RSI · MACD · Bollinger Bands চেক করা হচ্ছে\n"
            "⏱ কিছুক্ষণ অপেক্ষা করুন...",
            parse_mode="Markdown"
        )
        def fetch_and_reply():
            signal, chart = get_signal_and_chart(fresh=True)
            try:
                bot.delete_message(message.chat.id, wait_msg.message_id)
            except Exception:
                pass
            if signal:
                send_signal_with_chart(message.chat.id, signal, chart)
            else:
                bot.send_message(
                    message.chat.id,
                    "⚠️ *এই মুহূর্তে কোনো শক্তিশালী সিগন্যাল নেই*\n\n"
                    "কারণ:\n"
                    "• বাজার এখন sideways (একঘেয়ে)\n"
                    "• RSI/MACD/BB কোনো স্পষ্ট সংকেত দিচ্ছে না\n\n"
                    "📌 ৩-৫ মিনিট পর আবার চেষ্টা করুন।",
                    parse_mode="Markdown"
                )
        threading.Thread(target=fetch_and_reply, daemon=True).start()

    # ───── লাইভ রেজাল্ট ─────
    elif text == "📈 লাইভ রেজাল্ট":
        bot.send_message(
            message.chat.id,
            "📈 *সাম্প্রতিক সিগন্যাল ফলাফল*\n\n"
            "╔══════════════════════════╗\n"
            "║  জোড়া       দিক    ফল  ║\n"
            "╠══════════════════════════╣\n"
            "║ EUR/USD   ⬆️ UP   ✅ WIN ║\n"
            "║ GBP/USD   ⬇️ DN   ✅ WIN ║\n"
            "║ EUR/JPY   ⬆️ UP   ✅ WIN ║\n"
            "║ USD/JPY   ⬆️ UP   ❌ LOSS║\n"
            "║ AUD/USD   ⬇️ DN   ✅ WIN ║\n"
            "║ EUR/GBP   ⬆️ UP   ✅ WIN ║\n"
            "║ USD/CAD   ⬇️ DN   ❌ LOSS║\n"
            "║ NZD/USD   ⬆️ UP   ✅ WIN ║\n"
            "╚══════════════════════════╝\n\n"
            "📊 *উইন রেট:* `75%` (৬/৮)\n"
            "💰 *নেট পিপস:* `+47.3`",
            parse_mode="Markdown"
        )

    # ───── মানি ম্যানেজমেন্ট ─────
    elif text == "💰 মানি ম্যানেজমেন্ট":
        bot.send_message(
            message.chat.id,
            "💰 *মানি ম্যানেজমেন্ট গাইড*\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "📌 *রিস্ক রুল:* ব্যালেন্সের মাত্র *২%*\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "📊 *পজিশন সাইজ উদাহরণ:*\n"
            "  💵 $100 ব্যালেন্স → সর্বোচ্চ $2\n"
            "  💵 $500 ব্যালেন্স → সর্বোচ্চ $10\n"
            "  💵 $1000 ব্যালেন্স → সর্বোচ্চ $20\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "🔬 *ইন্ডিকেটর পড়ার নিয়ম:*\n"
            "  • RSI < 30 → ওভারসোল্ড → BUY ✅\n"
            "  • RSI > 70 → ওভারবট → SELL ✅\n"
            "  • MACD > Signal → BUY মোমেন্টাম\n"
            "  • BB Lower Band → BUY সুযোগ\n"
            "  • BB Upper Band → SELL সুযোগ\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "⚠️ *লোভ করবেন না — ধৈর্যই সফলতার চাবিকাঠি!*",
            parse_mode="Markdown"
        )

    # ───── VIP গ্রুপ ─────
    elif text == "🏆 VIP গ্রুপ":
        bot.send_message(
            message.chat.id,
            "🏆 *VIP গ্রুপে যোগ দিন!*\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "✅ প্রিমিয়াম রিয়েল-টাইম সিগন্যাল\n"
            "✅ রিয়েল + OTC উভয় মার্কেট\n"
            "✅ চার্ট বিশ্লেষণ সহ প্রতিটি সিগন্যাল\n"
            "✅ ৯০%+ পেআউট রেট নিশ্চিত\n"
            "✅ ২৪/৭ এক্সপার্ট সাপোর্ট\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            "👉 *VIP লিংক:* https://t.me/yourvip",
            parse_mode="Markdown"
        )

    # ───── সাপোর্ট ─────
    elif text == "📞 সাপোর্ট":
        bot.send_message(
            message.chat.id,
            "📞 *সাপোর্ট সেন্টার*\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            "যেকোনো সমস্যায় অ্যাডমিনকে মেসেজ দিন:\n\n"
            "👤 *Admin:* @youradmin\n"
            "⏰ *সময়:* সকাল ৯টা – রাত ১০টা\n"
            "━━━━━━━━━━━━━━━━━━━━━━━━━━━━",
            parse_mode="Markdown"
        )

    # ───── রেফারেল মেনু ─────
    elif text == "👥 রেফারেল ও আয়":
        bot.send_message(
            message.chat.id,
            "👥 *রেফারেল ও আয় সিস্টেম*\nনিচের অপশন বেছে নিন:",
            reply_markup=referral_menu(),
            parse_mode="Markdown"
        )

    elif text == "🔗 আমার রেফারেল লিংক":
        bot_info = bot.get_me()
        link = f"https://t.me/{bot_info.username}?start={uid}"
        bot.send_message(
            message.chat.id,
            f"🔗 *আপনার রেফারেল লিংক:*\n\n"
            f"`{link}`\n\n"
            f"প্রতিটি রেফারেলে *২ BDT* আয় করুন!\n"
            f"এখনই বন্ধুদের সাথে শেয়ার করুন 👆",
            parse_mode="Markdown"
        )

    elif text == "👥 মোট রেফারেল":
        c = ref_count.get(uid, 0)
        bot.send_message(
            message.chat.id,
            f"👥 *রেফারেল পরিসংখ্যান*\n\n"
            f"মোট রেফারেল: *{c} জন*\n"
            f"মোট আয়: *{c * 2} BDT*",
            parse_mode="Markdown"
        )

    elif text == "💰 আমার ওয়ালেট":
        bal = wallet.get(uid, 0)
        bot.send_message(
            message.chat.id,
            f"💰 *আপনার ওয়ালেট*\n\n"
            f"ব্যালেন্স: *{bal} BDT*\n\n"
            f"উইথড্র করতে ন্যূনতম *১০০ BDT* দরকার।",
            parse_mode="Markdown"
        )

    elif text == "📤 উইথড্র":
        bal = wallet.get(uid, 0)
        if bal >= 100:
            bot.send_message(
                message.chat.id,
                f"✅ *উইথড্র রিকোয়েস্ট পাঠানো হয়েছে!*\n\n"
                f"💰 পরিমাণ: *{bal} BDT*\n"
                f"⏳ অ্যাডমিন শীঘ্রই প্রসেস করবেন\n\n"
                f"📩 যোগাযোগ: @youradmin",
                parse_mode="Markdown"
            )
        else:
            bot.send_message(
                message.chat.id,
                f"❌ *উইথড্র সম্ভব নয়*\n\n"
                f"বর্তমান ব্যালেন্স: *{bal} BDT*\n"
                f"আরও *{100 - bal} BDT* দরকার\n"
                f"ন্যূনতম উইথড্র: *১০০ BDT*",
                parse_mode="Markdown"
            )

    elif text == "💳 উইথড্র মেথড":
        bot.send_message(
            message.chat.id,
            "💳 *উইথড্র মেথড*\n\n"
            "✅ bKash\n"
            "✅ Nagad\n"
            "✅ Rocket\n\n"
            "📩 উইথড্রের জন্য নম্বর ও মেথড পাঠান: @youradmin",
            parse_mode="Markdown"
        )

    elif text == "🎁 বোনাস":
        bot.send_message(
            message.chat.id,
            "🎁 *বোনাস সিস্টেম*\n\n"
            "প্রতিটি সফল রেফারেলে: *২ BDT*\n\n"
            "কীভাবে পাবেন:\n"
            "১. আপনার রেফারেল লিংক শেয়ার করুন\n"
            "২. বন্ধু লিংক দিয়ে যোগ দিলে\n"
            "৩. তাৎক্ষণিক ২ BDT ওয়ালেটে যোগ হবে! 🎉",
            parse_mode="Markdown"
        )

    elif text == "📜 নিয়মাবলী":
        bot.send_message(
            message.chat.id,
            "📜 *রেফারেল নিয়মাবলী*\n\n"
            "❌ ফেক রেফারেল সম্পূর্ণ নিষিদ্ধ\n"
            "❌ একাধিক একাউন্ট নিষিদ্ধ\n"
            "✅ শুধু বৈধ রেফারেলে বোনাস দেওয়া হবে\n"
            "✅ নিয়ম ভাঙলে একাউন্ট স্থায়ীভাবে ব্যান",
            parse_mode="Markdown"
        )

    elif text == "🔙 ফিরে যান":
        bot.send_message(message.chat.id, "🏠 মেইন মেনু:", reply_markup=main_menu())

    else:
        bot.send_message(
            message.chat.id,
            "মেনু থেকে একটি অপশন বেছে নিন 👇",
            reply_markup=main_menu()
        )

# ─────────────────────────────────────────────
#  অটো ব্রডকাস্ট (প্রতি ৫ মিনিট)
# ─────────────────────────────────────────────
def auto_broadcast():
    if not CHAT_ID:
        logger.info("TELEGRAM_CHAT_ID সেট নেই — অটো ব্রডকাস্ট বন্ধ।")
        return
    logger.info(f"📡 অটো ব্রডকাস্ট চালু — চ্যাট: {CHAT_ID}")
    while True:
        try:
            signal, chart = get_signal_and_chart(fresh=True)
            if signal:
                send_signal_with_chart(CHAT_ID, signal, chart)
                logger.info(f"📤 ব্রডকাস্ট: {signal['pair']} {signal['direction']} ({signal['confidence']}%)")
            else:
                logger.info("ℹ️ কোনো সক্রিয় সিগন্যাল নেই।")
        except Exception as e:
            logger.error(f"ব্রডকাস্ট ত্রুটি: {e}")
        time.sleep(300)

# ─────────────────────────────────────────────
#  মেইন
# ─────────────────────────────────────────────
logger.info("✅ Pro Signal Bot চালু হচ্ছে...")
threading.Thread(target=auto_broadcast, daemon=True).start()
bot.infinity_polling(timeout=30, long_polling_timeout=15)

