# Hướng dẫn chạy project (Koerner Hall 3D)

Project web 3D mô phỏng khán phòng **Koerner Hall** (1,135 chỗ ngồi) và cây đàn **c. 1780 Stein-Schule Fortepiano**, xuất từ Google AI Studio (`Three.js` + `Vite`).

## Yêu cầu môi trường
- **Bun** (khuyến nghị, có sẵn `bun.lock`) hoặc **Node.js + npm**
- Kết nối Internet khi chạy lần đầu để tải các model 3D (`.glb`), lightmap 4K, HDR và file âm thanh từ `gstatic.com` (được proxy qua `/gstatic-koerner` trong `vite.config.ts`).
- Không cần cấu hình `GEMINI_API_KEY` (file `README.md` gốc chỉ là mẫu mặc định của AI Studio).

---

## Cách chạy trên Windows

Mở PowerShell hoặc Terminal trong thư mục project:

```powershell
cd D:\REA-reverse-ws\3d-booking-seat\gg-aistudio-piano-booking
```

### Cách 1: Dùng Bun (khuyến nghị)
```powershell
bun install
bunx vite --port=3000 --host=0.0.0.0
```

### Cách 2: Dùng npm
```powershell
npm install
npx vite --port=3000 --host=0.0.0.0
```

Sau khi server khởi chạy, mở trình duyệt vào:
- `http://localhost:3000`

> **Lưu ý trên Windows:** Không chạy trực tiếp `npm run dev` trên `cmd.exe`/PowerShell vì hook `predev` trong `package.json` (`[ -d node_modules/.bin ] || bun install || npm install`) dùng cú pháp shell Linux/POSIX và sẽ báo lỗi trên `cmd.exe`. Dùng `bunx vite ...` hoặc `npx vite ...` như trên sẽ chạy trực tiếp server mà không gặp lỗi này.

---

## Build bản production (tùy chọn)
```powershell
bunx vite build
bunx vite preview --port=3000 --host=0.0.0.0
```
Khi chạy `vite build`, plugin `gstaticKoernerGlbPlugin` trong `vite.config.ts` sẽ tự động tải 3 file `.glb` (`koerner_hall.glb`, `chair_koerner.glb`, `stein_1780_fortepiano.glb`) vào thư mục `dist/gstatic-koerner/`.

---

## Điều khiển nhanh trong ứng dụng
- **Space**: Phát / tạm dừng bản thu đàn fortepiano
- **Nhấp vào ghế / nút tên ghế dưới thanh HUD**: Mở sơ đồ 2D các tầng (Orchestra, Lower Balcony, Upper Balcony, Choir Loft) để nhảy đến ghế bất kỳ
- **P**: Chuyển chế độ `Seated` / `Piano` / `Walk`
- **Cuộn chuột**: Zoom (`50mm` / `32mm`)
