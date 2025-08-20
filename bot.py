import os
import sys
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    Application, CommandHandler, ContextTypes,
    ConversationHandler, MessageHandler, filters
)
from calc import calculate_bmr

# Conversation states
BF_KNOWN, BF_VALUE, SEX, AGE, HEIGHT, WEIGHT, ACTIVITY = range(7)

# /start command
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Hi! I’m Gymini 🤖. Ready to help with your macros 💪")

# Start BMR flow
async def bmr_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "Let’s calculate your BMR 🔥 (energy used at rest).\n"
        "If you know your body-fat % or lean mass, I can use a more accurate formula from sports science.\n\n"
        "Do you know your body-fat % (or lean mass)?"
    )
    kb = ReplyKeyboardMarkup([["Yes"], ["No / not sure"]],
                             one_time_keyboard=True, resize_keyboard=True)
    await update.message.reply_text(text, reply_markup=kb)
    return BF_KNOWN


async def bmr_bodyfat_known(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answer = (update.message.text or "").strip().lower()
    if answer.startswith("yes"):
        await update.message.reply_text(
            "Great — please send your body-fat % (e.g. `25`) "
            "or your lean mass in kg (e.g. `45 kg`).",
            reply_markup=ReplyKeyboardRemove()
        )
        return BF_VALUE
    # continue without body fat
    return await ask_sex(update, context)


async def bmr_bodyfat_value(update: Update, context: ContextTypes.DEFAULT_TYPE):
    raw = (update.message.text or "").strip().lower()
    nums = "".join(ch for ch in raw if (ch.isdigit() or ch == "."))
    if not nums:
        await update.message.reply_text("Please send a number like `25` (for %) or `45` (for kg).")
        return BF_VALUE

    if "kg" in raw:
        context.user_data["lean_mass_kg"] = float(nums)
    else:
        context.user_data["body_fat_pct"] = float(nums)

    return await ask_sex(update, context)


async def ask_sex(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "To make the formula accurate, I need your sex assigned at birth.\n"
        "Most scientific equations still use this factor.\n\n"
        "Please choose:"
    )
    kb = ReplyKeyboardMarkup([["Female"], ["Male"], ["Prefer not to say"]],
                             one_time_keyboard=True, resize_keyboard=True)
    await update.message.reply_text(text, reply_markup=kb)
    return SEX


async def bmr_sex(update: Update, context: ContextTypes.DEFAULT_TYPE):
    sex = (update.message.text or "").strip().lower()
    if sex not in ["female", "male", "prefer not to say"]:
        await update.message.reply_text("Please tap one of the buttons: Female, Male, or Prefer not to say.")
        return SEX
    context.user_data["sex"] = "female" if sex == "female" else ("male" if sex == "male" else None)

    await update.message.reply_text("Age (years)?", reply_markup=ReplyKeyboardRemove())
    return AGE


async def bmr_age(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        age = int((update.message.text or "").strip())
        if not (10 <= age <= 90):
            raise ValueError()
    except ValueError:
        await update.message.reply_text("Please enter a whole number between 10 and 90.")
        return AGE
    context.user_data["age"] = age

    await update.message.reply_text("Height in cm?")
    return HEIGHT


async def bmr_height(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        h = int((update.message.text or "").strip())
        if not (120 <= h <= 220):
            raise ValueError()
    except ValueError:
        await update.message.reply_text("Please enter height in cm (e.g. 164).")
        return HEIGHT
    context.user_data["height_cm"] = h

    await update.message.reply_text("Weight in kg?")
    return WEIGHT


async def bmr_weight(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        w = float((update.message.text or "").strip())
        if not (30 <= w <= 250):
            raise ValueError()
    except ValueError:
        await update.message.reply_text("Please enter weight in kg (e.g. 60).")
        return WEIGHT
    context.user_data["weight_kg"] = w

    # Compute BMR
    sex = context.user_data.get("sex")
    age = context.user_data["age"]
    height = context.user_data["height_cm"]
    weight = context.user_data["weight_kg"]
    body_fat_pct = context.user_data.get("body_fat_pct")

    try:
        result = calculate_bmr(
            sex=sex,
            age=age,
            height_cm=height,
            weight_kg=weight,
            body_fat_pct=body_fat_pct,
        )
        context.user_data["bmr"] = result["bmr"]

        msg = (
            f"Your BMR: {round(result['bmr'])} kcal/day "
            f"(method: {result.get('method','N/A')}).\n\n"
            "Next, let’s estimate your *TDEE* — your total daily energy expenditure "
            "(this adds your activity level)."
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

        kb = ReplyKeyboardMarkup(
            [["Mostly sitting (≈1.5)"], ["On my feet / walk daily (≈1.7)"], ["Very active / manual work (≈2.2)"]],
            one_time_keyboard=True,
            resize_keyboard=True
        )
        await update.message.reply_text("Which option best matches your daily routine?", reply_markup=kb)
        return ACTIVITY

    except Exception as e:
        msg = "Sorry — I couldn’t compute that just now. Please try /bmr again."
        await update.message.reply_text(msg)
        return ConversationHandler.END


async def bmr_activity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").lower()
    pal_map = {
        "mostly sitting": 1.5,
        "on my feet": 1.7,
        "very active": 2.2,
    }

    pal = None
    for k, v in pal_map.items():
        if k in text:
            pal = v
            break

    if not pal:
        await update.message.reply_text("Please pick one of the buttons 😊")
        return ACTIVITY

    bmr = context.user_data.get("bmr")
    tdee = round(bmr * pal)

    msg = (
        f"✅ Got it. Based on your activity, your estimated *TDEE* is **{tdee} kcal/day**.\n\n"
        "That’s how much energy you burn on average. Next we’ll look at your training schedule."
    )
    await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=ReplyKeyboardRemove())

    context.user_data["tdee"] = tdee
    return ConversationHandler.END


async def bmr_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Cancelled. You can start again any time with /bmr.",
                                    reply_markup=ReplyKeyboardRemove())
    return ConversationHandler.END


def main():
    TOKEN = os.getenv("TELEGRAM_TOKEN")
    if not TOKEN:
        print("❌ ERROR: TELEGRAM_TOKEN not set in environment variables.")
        sys.exit(1)

    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))

    # /bmr conversation
    bmr_conv = ConversationHandler(
        entry_points=[CommandHandler("bmr", bmr_start)],
        states={
            BF_KNOWN: [MessageHandler(filters.TEXT & ~filters.COMMAND, bmr_bodyfat_known)],
            BF_VALUE: [MessageHandler(filters.TEXT & ~filters.COMMAND, bmr_bodyfat_value)],
            SEX:      [MessageHandler(filters.TEXT & ~filters.COMMAND, bmr_sex)],
            AGE:      [MessageHandler(filters.TEXT & ~filters.COMMAND, bmr_age)],
            HEIGHT:   [MessageHandler(filters.TEXT & ~filters.COMMAND, bmr_height)],
            WEIGHT:   [MessageHandler(filters.TEXT & ~filters.COMMAND, bmr_weight)],
            ACTIVITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, bmr_activity)],
        },
        fallbacks=[CommandHandler("cancel", bmr_cancel)],
    )
    app.add_handler(bmr_conv)

    app.run_polling()


if __name__ == "__main__":
    main()


