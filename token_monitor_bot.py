import discord
from discord.ext import commands
import requests
import threading
import time
import logging
from datetime import datetime
import os
import asyncio

# ==================== CONFIGURATION ====================
BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"  # Thay bằng token bot của bạn
OWNER_ID = 1145570035230838857  # Thay bằng Discord ID của bạn
OWNER_CHANNEL_ID = None  # (Optional) Channel ID để nhận thông báo token hết hạn
PREFIX = "!"

# ==================== LOGGING SETUP ====================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('token_monitor.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ==================== TOKEN STORAGE ====================
# Dict structure: {token: {"username": str, "thread": threading.Thread, "stop_event": threading.Event}}
monitored_tokens = {}
tokens_lock = threading.Lock()

# ==================== INTENTS ====================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

# ==================== HELPER FUNCTIONS ====================
def is_owner(ctx):
    """Check if command sender is the owner"""
    return ctx.author.id == OWNER_ID

def mask_token(token):
    """Mask token for display (show first 8 and last 4 characters)"""
    if len(token) < 12:
        return "***"
    return f"{token[:8]}...{token[-4:]}"

def validate_token(token):
    """
    Validate token by sending request to Discord API
    Returns: (is_valid: bool, username: str or None, error: str or None)
    """
    headers = {
        "Authorization": token,
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.get(
            "https://discord.com/api/v9/users/@me",
            headers=headers,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            username = data.get("username", "Unknown")
            return True, username, None
        elif response.status_code == 401:
            return False, None, "Token expired or invalid"
        elif response.status_code == 429:
            retry_after = int(response.headers.get("Retry-After", 5))
            return None, None, f"Rate limited. Retry after {retry_after}s"
        else:
            return False, None, f"HTTP {response.status_code}"
            
    except requests.exceptions.Timeout:
        return None, None, "Request timeout"
    except requests.exceptions.ConnectionError:
        return None, None, "Connection error"
    except requests.exceptions.RequestException as e:
        return None, None, f"Request error: {str(e)}"

def monitor_token(token, stop_event):
    """
    Monitor a single token in a daemon thread
    Checks token validity every 30 seconds
    """
    while not stop_event.is_set():
        try:
            is_valid, username, error = validate_token(token)
            
            if is_valid:
                logger.info(f"Token {mask_token(token)} - OK - Username: {username}")
                # Update username in storage
                with tokens_lock:
                    if token in monitored_tokens:
                        monitored_tokens[token]["username"] = username
                        
            elif is_valid is False:
                # Token expired, remove from monitoring
                logger.warning(f"Token {mask_token(token)} - EXPIRED - {error}")
                logger.info(f"Removing expired token {mask_token(token)} from monitoring")

                username = None
                with tokens_lock:
                    if token in monitored_tokens:
                        username = monitored_tokens[token].get("username", "Unknown")
                        del monitored_tokens[token]

                # Log to file with timestamp
                with open('token_monitor.log', 'a', encoding='utf-8') as f:
                    f.write(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Token {mask_token(token)} expired and removed from monitoring\n")

                # Send notification to Discord channel if configured
                if OWNER_CHANNEL_ID and bot.is_ready():
                    try:
                        channel = bot.get_channel(OWNER_CHANNEL_ID)
                        if channel:
                            # Use asyncio.run_coroutine_threadsafe to call async function from thread
                            loop = asyncio.get_event_loop()
                            asyncio.run_coroutine_threadsafe(
                                channel.send(f"⚠️ **Token hết hạn!**\nToken: `{mask_token(token)}`\nUser: {username}\nThời gian: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"),
                                loop
                            )
                    except Exception as e:
                        logger.error(f"Failed to send notification: {str(e)}")

                break  # Exit the monitoring loop
                
            else:
                # Network error or rate limit, wait and retry
                logger.warning(f"Token {mask_token(token)} - Error: {error}")
                if "Rate limited" in error:
                    retry_after = int(error.split()[-1].replace('s', ''))
                    time.sleep(retry_after)
                    continue
                else:
                    time.sleep(10)
                    continue
                    
        except Exception as e:
            logger.error(f"Unexpected error monitoring token {mask_token(token)}: {str(e)}")
            time.sleep(10)
            continue
        
        # Wait 30 seconds before next check
        stop_event.wait(30)

# ==================== BOT SETUP ====================
bot = commands.Bot(command_prefix=PREFIX, intents=intents)

@bot.event
async def on_ready():
    logger.info(f"Bot đã sẵn sàng! Đăng nhập dưới tên: {bot.user.name}")
    logger.info(f"Owner ID: {OWNER_ID}")

# ==================== COMMANDS ====================

@bot.command(name='themtoken')
async def add_tokens(ctx, *tokens):
    """
    Thêm một hoặc nhiều token vào danh sách theo dõi
    Usage: !themtoken <token1> <token2> ...
    """
    if not is_owner(ctx):
        await ctx.send("❌ Bạn không có quyền sử dụng lệnh này!")
        return
    
    if not tokens:
        await ctx.send("❌ Vui lòng cung cấp ít nhất một token để theo dõi!")
        await ctx.send("Usage: `!themtoken <token1> <token2> ...`")
        return
    
    added = []
    already_monitored = []
    invalid = []
    
    for token in tokens:
        # Check if token is already being monitored
        with tokens_lock:
            if token in monitored_tokens:
                already_monitored.append(mask_token(token))
                continue
        
        # Validate token before adding
        is_valid, username, error = validate_token(token)
        
        if is_valid:
            # Create stop event and start monitoring thread
            stop_event = threading.Event()
            monitor_thread = threading.Thread(
                target=monitor_token,
                args=(token, stop_event),
                daemon=True
            )
            
            with tokens_lock:
                monitored_tokens[token] = {
                    "username": username,
                    "thread": monitor_thread,
                    "stop_event": stop_event
                }
            
            monitor_thread.start()
            added.append(f"{mask_token(token)} ({username})")
            logger.info(f"Started monitoring token {mask_token(token)} for user {username}")
            
        elif is_valid is False:
            invalid.append(f"{mask_token(token)} - {error}")
        else:
            # Network error, still add to monitoring (will retry)
            stop_event = threading.Event()
            monitor_thread = threading.Thread(
                target=monitor_token,
                args=(token, stop_event),
                daemon=True
            )
            
            with tokens_lock:
                monitored_tokens[token] = {
                    "username": "Unknown",
                    "thread": monitor_thread,
                    "stop_event": stop_event
                }
            
            monitor_thread.start()
            added.append(f"{mask_token(token)} (will retry)")
            logger.info(f"Started monitoring token {mask_token(token)} (will retry due to network error)")
    
    # Send response
    response_parts = []
    if added:
        response_parts.append(f"✅ Đã thêm {len(added)} token vào danh sách theo dõi:")
        response_parts.extend([f"  • {item}" for item in added])
    
    if already_monitored:
        response_parts.append(f"⚠️ {len(already_monitored)} token đã được theo dõi:")
        response_parts.extend([f"  • {item}" for item in already_monitored])
    
    if invalid:
        response_parts.append(f"❌ {len(invalid)} token không hợp lệ:")
        response_parts.extend([f"  • {item}" for item in invalid])
    
    await ctx.send("\n".join(response_parts))

@bot.command(name='dungtheodoi')
async def remove_token(ctx, token: str):
    """
    Ngừng theo dõi một token cụ thể
    Usage: !dungtheodoi <token>
    """
    if not is_owner(ctx):
        await ctx.send("❌ Bạn không có quyền sử dụng lệnh này!")
        return
    
    with tokens_lock:
        if token not in monitored_tokens:
            await ctx.send(f"❌ Token {mask_token(token)} không có trong danh sách theo dõi!")
            return
        
        # Stop the monitoring thread
        monitored_tokens[token]["stop_event"].set()
        username = monitored_tokens[token]["username"]
        del monitored_tokens[token]
    
    logger.info(f"Stopped monitoring token {mask_token(token)} for user {username}")
    await ctx.send(f"✅ Đã ngừng theo dõi token {mask_token(token)} (User: {username})")

@bot.command(name='danhsach')
async def list_tokens(ctx):
    """
    Hiển thị danh sách token đang theo dõi
    Usage: !danhsach
    """
    if not is_owner(ctx):
        await ctx.send("❌ Bạn không có quyền sử dụng lệnh này!")
        return
    
    with tokens_lock:
        if not monitored_tokens:
            await ctx.send("📋 Danh sách theo dõi hiện đang trống.")
            return
        
        token_list = []
        for token, info in monitored_tokens.items():
            masked = mask_token(token)
            username = info.get("username", "Unknown")
            token_list.append(f"  • {masked} - {username}")
    
    response = f"📋 Danh sách token đang theo dõi ({len(monitored_tokens)}):\n" + "\n".join(token_list)
    await ctx.send(response)

@bot.command(name='help')
async def help_command(ctx):
    """
    Hiển thị trợ giúp
    """
    if not is_owner(ctx):
        await ctx.send("❌ Bạn không có quyền sử dụng lệnh này!")
        return
    
    help_text = """
📖 **Trợ giúp Bot Theo Dõi Token**

**Các lệnh có sẵn:**
• `!themtoken <token1> <token2> ...` - Thêm token vào danh sách theo dõi
• `!dungtheodoi <token>` - Ngừng theo dõi một token
• `!danhsach` - Hiển thị danh sách token đang theo dõi
• `!help` - Hiển thị trợ giúp này

**Lưu ý:**
• Bot sẽ kiểm tra token mỗi 30 giây
• Token hết hạn sẽ tự động bị xóa khỏi danh sách
• Tất cả hành động được ghi log trong token_monitor.log
"""
    await ctx.send(help_text)

# ==================== ERROR HANDLING ====================
@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return  # Ignore unknown commands
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"❌ Thiếu tham số: {error.param.name}")
    elif isinstance(error, commands.BadArgument):
        await ctx.send(f"❌ Tham số không hợp lệ: {str(error)}")
    else:
        logger.error(f"Command error: {str(error)}")
        await ctx.send(f"❌ Có lỗi xảy ra: {str(error)}")

# ==================== CLEANUP ON SHUTDOWN ====================
@bot.event
async def on_close():
    """Stop all monitoring threads when bot shuts down"""
    logger.info("Shutting down bot, stopping all monitoring threads...")
    with tokens_lock:
        for token, info in monitored_tokens.items():
            info["stop_event"].set()
            logger.info(f"Stopped monitoring token {mask_token(token)}")

# ==================== MAIN ====================
if __name__ == "__main__":
    # Check if BOT_TOKEN and OWNER_ID are configured
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("❌ LỖI: Vui lòng cấu hình BOT_TOKEN và OWNER_ID trong file!")
        print("   - BOT_TOKEN: Token bot Discord của bạn")
        print("   - OWNER_ID: Discord ID của bạn (số)")
        exit(1)
    
    try:
        bot.run(BOT_TOKEN)
    except KeyboardInterrupt:
        logger.info("Bot bị dừng bởi người dùng")
    except Exception as e:
        logger.error(f"Lỗi khi chạy bot: {str(e)}")
        raise
