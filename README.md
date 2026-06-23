# Discord Token Monitor Bot with Web Dashboard

Bot Discord để giám sát trạng thái token Discord cá nhân với giao diện web đẹp mắt. Bot kiểm tra token còn hiệu lực hay không và tự động xóa token hết hạn khỏi danh sách theo dõi.

## ✨ Tính năng

### Discord Bot
- ✅ Kiểm tra token mỗi 30 giây
- ✅ Tự động xóa token hết hạn
- ✅ Ghi log ra console và file `token_monitor.log`
- ✅ Xử lý rate limit (HTTP 429) với Retry-After header
- ✅ Xử lý lỗi mạng (timeout, connection error)
- ✅ Mỗi token chạy trong thread daemon riêng
- ✅ Bảo vệ dict token bằng threading.Lock
- ✅ Chỉ chủ sở hữu mới có thể sử dụng lệnh
- ✅ Mask token khi hiển thị (chỉ hiện 8 ký tự đầu và 4 ký tự cuối)
- ✅ Thông báo token hết hạn qua Discord channel (tùy chọn)

### Web Dashboard
- 🎨 Giao diện đẹp mắt theo phong cách Discord
- 📊 Monitoring CPU, RAM, Disk usage theo thời gian thực
- ➕ Thêm/xóa token trực tiếp trên web
- 👁️ Xem danh sách token đang theo dõi
- 📜 Xem log real-time
- 🔄 Auto-refresh mỗi 5 giây
- 📱 Responsive design

## Yêu cầu

- Python 3.8 trở lên
- discord.py >= 2.0
- requests
- flask
- psutil

## Cài đặt Local

1. **Clone hoặc tải code về máy**

2. **Cài đặt dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Cấu hình bot:**
   - Mở file `token_monitor_bot.py`
   - Thay đổi các giá trị sau:
     ```python
     BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"  # Thay bằng token bot của bạn
     OWNER_ID = 123456789012345678      # Thay bằng Discord ID của bạn
     OWNER_CHANNEL_ID = None            # (Optional) Channel ID để nhận thông báo
     ```

   **Lấy BOT_TOKEN:**
   - Vào [Discord Developer Portal](https://discord.com/developers/applications)
   - Tạo application mới hoặc chọn application có sẵn
   - Vào tab "Bot" → Click "Reset Token" hoặc "Copy Token"
   - Bật các quyền: "Message Content Intent", "Server Members Intent"

   **Lấy OWNER_ID:**
   - Bật Developer Mode trong Discord (Settings → Advanced → Developer Mode)
   - Right-click vào tên mình → chọn "Copy User ID"

4. **Mời bot vào server:**
   - Vào Discord Developer Portal → OAuth2 → URL Generator
   - Chọn scopes: `bot`
   - Chọn permissions: `Send Messages`, `Read Messages/View Channels`, "Read Message History"
   - Copy URL và mở trong trình duyệt để mời bot vào server

## Chạy Local

**Chạy cả bot và web service:**
```bash
python app.py
```

**Chỉ chạy bot:**
```bash
python token_monitor_bot.py
```

**Chỉ chạy web service:**
```bash
python web_service.py
```

Sau khi chạy, truy cập dashboard tại: `http://localhost:5000`

## Deploy lên Render (24/7 Free)

### Bước 1: Chuẩn bị GitHub Repository

1. Push code lên GitHub repository
2. Đảm bảo file `.gitignore` đã được thêm để không push sensitive data

### Bước 2: Tạo Render Service

1. Đăng nhập vào [Render](https://render.com)
2. Click "New +" → "Web Service"
3. Kết nối GitHub repository của bạn
4. Configure service:

   **Name:** `token-monitor`

   **Region:** Chọn region gần bạn (Oregon, Singapore, v.v.)

   **Branch:** `main`

   **Runtime:** `Python 3`

   **Build Command:** `pip install -r requirements.txt`

   **Start Command:** `python app.py`

   **Instance Type:** `Free`

### Bước 3: Cấu hình Environment Variables

Trong tab "Environment", thêm các biến sau:

| Key | Value | Sync |
|-----|-------|------|
| `BOT_TOKEN` | Token bot Discord của bạn | No |
| `OWNER_ID` | Discord ID của bạn | No |
| `OWNER_CHANNEL_ID` | (Optional) Channel ID để nhận thông báo | No |
| `PORT` | `10000` | Yes |

**Lưu ý:** Đặt `Sync: No` cho BOT_TOKEN và OWNER_ID để bảo mật.

### Bước 4: Deploy

1. Click "Create Web Service"
2. Render sẽ tự động build và deploy
3. Sau khi deploy xong, bạn sẽ nhận được URL như: `https://token-monitor.onrender.com`

### Bước 5: Truy cập Dashboard

- Mở URL: `https://token-monitor.onrender.com`
- Bạn sẽ thấy dashboard với system stats và token management

### Tự động với render.yaml

Nếu bạn đã có file `render.yaml` trong repo, Render sẽ tự động cấu hình khi bạn connect repo:

1. Vào Render → Dashboard
2. Click "New +" → "Blueprint"
3. Kết nối GitHub repository
4. Render sẽ đọc file `render.yaml` và tự động tạo service
5. Chỉ cần thêm environment variables trong tab "Environment"

## Lệnh Discord Bot

Chỉ chủ sở hữu (OWNER_ID) mới có thể sử dụng các lệnh sau:

### `!themtoken <token1> <token2> ...`
Thêm một hoặc nhiều token vào danh sách theo dõi.

**Ví dụ:**
```
!themtoken abc123xyz... def456uvw...
```

### `!dungtheodoi <token>`
Ngừng theo dõi một token cụ thể.

**Ví dụ:**
```
!dungtheodoi abc123xyz...
```

### `!danhsach`
Hiển thị danh sách token đang theo dõi (token được che đi phần lớn).

**Ví dụ:**
```
!danhsach
```

### `!help`
Hiển thị trợ giúp.

## Web API Endpoints

### Public Endpoints
- `GET /` - Dashboard UI
- `GET /health` - Health check (cho Render)
- `GET /api/stats` - System statistics (CPU, RAM, Disk)
- `GET /api/tokens` - Danh sách token đang theo dõi
- `GET /api/logs` - Log gần đây

### Protected Endpoints (Nên dùng authentication trong production)
- `POST /api/tokens` - Thêm token mới
- `DELETE /api/tokens/<masked_token>` - Xóa token
- `POST /api/validate` - Validate token

## Cấu trúc Project

```
.
├── app.py                      # Main entry point (chạy cả bot + web)
├── token_monitor_bot.py        # Discord bot logic
├── web_service.py              # Flask web service
├── requirements.txt            # Python dependencies
├── render.yaml                 # Render configuration
├── .gitignore                  # Git ignore rules
├── templates/
│   └── dashboard.html          # Web dashboard UI
├── token_monitor.log           # Bot logs (tự động tạo)
└── app.log                     # Application logs (tự động tạo)
```

## Lưu ý quan trọng

- Bot này được thiết kế để giám sát token do chính chủ sở hữu quản lý
- Không tự động hóa hành vi người dùng, chỉ kiểm tra token còn hiệu lực
- Không vi phạm điều khoản Discord
- Token được lưu trong bộ nhớ (RAM), không lưu vào file hoặc database
- Khi bot tắt, tất cả thread giám sát sẽ được dừng
- Trên Render Free tier, service sẽ sleep sau 15 phút không hoạt động và sẽ wake up khi có request
- Để bot chạy 24/7 thực sự, cần upgrade lên paid plan hoặc dùng alternative như Railway, Heroku (paid)

## Xử lý lỗi

- **Network error**: Chờ 10s và thử lại
- **Rate limit (429)**: Tôn trọng Retry-After header
- **Token hết hạn (401)**: Tự động xóa khỏi danh sách và ghi log
- **Lỗi khác**: Ghi log và tiếp tục thử lại
- **Render timeout**: Free tier có thể sleep, cần trigger request để wake up

## Ví dụ log

```
2024-01-15 10:30:00 - INFO - Bot đã sẵn sàng! Đăng nhập dưới tên: TokenMonitorBot
2024-01-15 10:30:15 - INFO - Started monitoring token abc123xy...z123 for user john_doe
2024-01-15 10:30:45 - INFO - Token abc123xy...z123 - OK - Username: john_doe
2024-01-15 11:00:00 - WARNING - Token abc123xy...z123 - EXPIRED - Token expired or invalid
2024-01-15 11:00:00 - INFO - Removing expired token abc123xy...z123 from monitoring
```

## Hỗ trợ

Nếu gặp vấn đề, kiểm tra:
1. Python version >= 3.8
2. Đã cài đặt tất cả dependencies
3. BOT_TOKEN và OWNER_ID đã được cấu hình đúng
4. Bot có đủ permissions trong server
5. File `token_monitor.log` để xem chi tiết lỗi
6. Trên Render, kiểm tra logs trong tab "Logs"
7. Đảm bảo environment variables đã được set đúng

## Troubleshooting Render

**Bot không kết nối:**
- Kiểm tra BOT_TOKEN có đúng không
- Kiểm tra logs trong Render dashboard
- Đảm bảo bot có đủ intents

**Web dashboard không load:**
- Kiểm tra service có đang chạy không
- Kiểm tra PORT environment variable (should be 10000)
- View logs trong Render dashboard

**Service bị sleep:**
- Free tier sẽ sleep sau 15 phút không activity
- Sử dụng cron job hoặc uptime monitoring để keep alive
- Hoặc upgrade đến paid plan

## Security Best Practices

1. Không bao giờ commit BOT_TOKEN vào GitHub
2. Sử dụng environment variables cho sensitive data
3. Trong production, thêm authentication cho web API
4. Giới hạn access đến dashboard bằng IP whitelist hoặc password
5. Thường xuyên rotate tokens
6. Sử dụng HTTPS (Render tự động cung cấp)
