import threading
import sys
import os
import time
import signal
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log', encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Global flags for graceful shutdown
shutdown_event = threading.Event()

def run_discord_bot():
    """Run the Discord bot in a separate thread"""
    try:
        from token_monitor_bot import bot
        logger.info("Starting Discord bot...")
        bot.run(os.environ.get('BOT_TOKEN', 'YOUR_BOT_TOKEN_HERE'))
    except Exception as e:
        logger.error(f"Discord bot error: {str(e)}")
        if not shutdown_event.is_set():
            raise

def run_web_service():
    """Run the Flask web service in a separate thread"""
    try:
        from web_service import app
        port = int(os.environ.get('PORT', 5000))
        logger.info(f"Starting web service on port {port}...")
        app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)
    except Exception as e:
        logger.error(f"Web service error: {str(e)}")
        if not shutdown_event.is_set():
            raise

def signal_handler(signum, frame):
    """Handle shutdown signals gracefully"""
    logger.info(f"Received signal {signum}, initiating graceful shutdown...")
    shutdown_event.set()

    # Cleanup Discord bot
    try:
        from token_monitor_bot import monitored_tokens, tokens_lock, mask_token
        logger.info("Stopping all token monitoring threads...")
        with tokens_lock:
            for token, info in monitored_tokens.items():
                info["stop_event"].set()
                logger.info(f"Stopped monitoring token {mask_token(token)}")
    except Exception as e:
        logger.error(f"Error during cleanup: {str(e)}")

    logger.info("Shutdown complete")
    sys.exit(0)

def main():
    """Main entry point - runs both bot and web service"""
    # Register signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    logger.info("=" * 50)
    logger.info("Token Monitor Application Starting")
    logger.info("=" * 50)

    # Check if BOT_TOKEN is configured
    bot_token = os.environ.get('BOT_TOKEN', 'YOUR_BOT_TOKEN_HERE')
    if bot_token == 'YOUR_BOT_TOKEN_HERE':
        logger.error("BOT_TOKEN not configured! Please set the BOT_TOKEN environment variable.")
        logger.error("For local development, edit token_monitor_bot.py and set BOT_TOKEN.")
        sys.exit(1)

    # Create threads for bot and web service
    bot_thread = threading.Thread(target=run_discord_bot, daemon=True, name="DiscordBot")
    web_thread = threading.Thread(target=run_web_service, daemon=True, name="WebService")

    # Start both services
    bot_thread.start()
    web_thread.start()

    logger.info("Both services started successfully!")
    logger.info("Discord Bot: Running")
    logger.info("Web Service: Running on port {}".format(os.environ.get('PORT', 5000)))
    logger.info("Press Ctrl+C to stop")

    # Keep main thread alive
    try:
        while not shutdown_event.is_set():
            time.sleep(1)

            # Check if threads are still alive
            if not bot_thread.is_alive():
                logger.error("Discord bot thread died unexpectedly!")
                shutdown_event.set()

            if not web_thread.is_alive():
                logger.error("Web service thread died unexpectedly!")
                shutdown_event.set()

    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, shutting down...")
        shutdown_event.set()

    # Wait for threads to finish (with timeout)
    bot_thread.join(timeout=5)
    web_thread.join(timeout=5)

    logger.info("Application stopped")

if __name__ == "__main__":
    main()
