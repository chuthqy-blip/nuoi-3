from flask import Flask, render_template, jsonify, request
import psutil
import threading
import time
from datetime import datetime
import os
import sys

# Import the bot module for shared data
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from token_monitor_bot import monitored_tokens, tokens_lock, mask_token, validate_token, monitor_token, logger

app = Flask(__name__)

# ==================== SYSTEM MONITORING ====================
def get_system_stats():
    """Get CPU, RAM, and disk usage"""
    try:
        cpu_percent = psutil.cpu_percent(interval=1)
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        return {
            "cpu": {
                "percent": cpu_percent,
                "cores": psutil.cpu_count()
            },
            "ram": {
                "percent": ram.percent,
                "total_gb": round(ram.total / (1024**3), 2),
                "used_gb": round(ram.used / (1024**3), 2),
                "available_gb": round(ram.available / (1024**3), 2)
            },
            "disk": {
                "percent": disk.percent,
                "total_gb": round(disk.total / (1024**3), 2),
                "used_gb": round(disk.used / (1024**3), 2),
                "free_gb": round(disk.free / (1024**3), 2)
            },
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
    except Exception as e:
        logger.error(f"Error getting system stats: {str(e)}")
        return {
            "cpu": {"percent": 0, "cores": 0},
            "ram": {"percent": 0, "total_gb": 0, "used_gb": 0, "available_gb": 0},
            "disk": {"percent": 0, "total_gb": 0, "used_gb": 0, "free_gb": 0},
            "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "error": str(e)
        }

# ==================== API ENDPOINTS ====================

@app.route('/')
def index():
    """Render the dashboard"""
    return render_template('dashboard.html')

@app.route('/api/stats')
def api_stats():
    """Get system statistics"""
    return jsonify(get_system_stats())

@app.route('/api/tokens', methods=['GET'])
def api_get_tokens():
    """Get list of monitored tokens"""
    with tokens_lock:
        tokens_data = []
        for token, info in monitored_tokens.items():
            tokens_data.append({
                "masked": mask_token(token),
                "username": info.get("username", "Unknown"),
                "is_monitoring": info["thread"].is_alive() if info.get("thread") else False
            })
    
    return jsonify({
        "count": len(tokens_data),
        "tokens": tokens_data,
        "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })

@app.route('/api/tokens', methods=['POST'])
def api_add_token():
    """Add a new token to monitoring"""
    data = request.get_json()
    
    if not data or 'token' not in data:
        return jsonify({"error": "Token is required"}), 400
    
    token = data['token']
    
    # Check if already monitored
    with tokens_lock:
        if token in monitored_tokens:
            return jsonify({"error": "Token already being monitored"}), 400
    
    # Validate token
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
        logger.info(f"Added token {mask_token(token)} for user {username} via API")
        
        return jsonify({
            "success": True,
            "message": "Token added successfully",
            "masked": mask_token(token),
            "username": username
        })
    
    elif is_valid is False:
        return jsonify({"error": f"Invalid token: {error}"}), 400
    else:
        # Network error, still add to monitoring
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
        logger.info(f"Added token {mask_token(token)} via API (will retry)")
        
        return jsonify({
            "success": True,
            "message": "Token added (will retry due to network error)",
            "masked": mask_token(token),
            "username": "Unknown"
        })

@app.route('/api/tokens/<masked_token>', methods=['DELETE'])
def api_remove_token(masked_token):
    """Remove a token from monitoring"""
    # Find the actual token by masked version
    actual_token = None
    with tokens_lock:
        for token in monitored_tokens:
            if mask_token(token) == masked_token:
                actual_token = token
                break
    
    if not actual_token:
        return jsonify({"error": "Token not found"}), 404
    
    with tokens_lock:
        if actual_token not in monitored_tokens:
            return jsonify({"error": "Token not found"}), 404
        
        # Stop the monitoring thread
        monitored_tokens[actual_token]["stop_event"].set()
        username = monitored_tokens[actual_token].get("username", "Unknown")
        del monitored_tokens[actual_token]
    
    logger.info(f"Removed token {mask_token(actual_token)} for user {username} via API")
    
    return jsonify({
        "success": True,
        "message": "Token removed successfully",
        "masked": masked_token,
        "username": username
    })

@app.route('/api/validate', methods=['POST'])
def api_validate_token():
    """Validate a token without adding to monitoring"""
    data = request.get_json()
    
    if not data or 'token' not in data:
        return jsonify({"error": "Token is required"}), 400
    
    token = data['token']
    is_valid, username, error = validate_token(token)
    
    if is_valid:
        return jsonify({
            "valid": True,
            "username": username,
            "masked": mask_token(token)
        })
    elif is_valid is False:
        return jsonify({
            "valid": False,
            "error": error,
            "masked": mask_token(token)
        })
    else:
        return jsonify({
            "valid": None,
            "error": error,
            "masked": mask_token(token)
        })

@app.route('/health')
def health_check():
    """Health check endpoint for Render"""
    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "monitored_tokens": len(monitored_tokens)
    }), 200

@app.route('/api/logs')
def api_get_logs():
    """Get recent log entries"""
    try:
        log_file = 'token_monitor.log'
        if os.path.exists(log_file):
            with open(log_file, 'r', encoding='utf-8') as f:
                lines = f.readlines()
                # Return last 100 lines
                recent_logs = lines[-100:] if len(lines) > 100 else lines
                return jsonify({
                    "logs": [line.strip() for line in recent_logs],
                    "count": len(recent_logs)
                })
        else:
            return jsonify({"logs": [], "count": 0})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    # Run Flask app
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
