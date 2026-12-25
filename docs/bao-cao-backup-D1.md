# Báo cáo phần cá nhân: `backup.py` và thử nghiệm D1

- **Họ tên:** Huỳnh Bá Thi
- **MSSV:** ……………………
- **Mã nhóm:** K = 1181 (X = 11, Y = 81)
- **Phần phụ trách:** script sao lưu `scripts/backup.py` (Phần C) và thử nghiệm D1 – đứt link L13 giữa R1 và R3 (Phần D)
- **Môi trường:** Docker Compose v2, FRRouting 8.4.4, chạy ngày 25/12/2026

## Tóm tắt kết quả

| Việc đã làm | Kết quả |
|---|---|
| `backup.py` trước khi deploy | Lưu 3 file cấu hình ban đầu vào `scripts/backups/` |
| `backup.py` sau khi deploy & `verify.py --save` | Lưu 3 file cấu hình OSPF đầy đủ vào `scripts/backups/` |
| D1: R1 phát hiện đứt link L13 | < 1 giây (≈ 0.03 giây sau khi disconnect) |
| D1: mất kết nối h1 → srv3 | 1 gói (`seq=5`) ≈ 1 giây |
| D1: đường đi sau sự cố | Chuyển sang đường dự phòng `R1 → R2 → R3`, dịch vụ web vẫn chạy |
| D1: `verify.py` trong lúc sự cố | `RESULT: FAIL` (FAIL mục OSPF Full neighbors trên `r1`, thiếu `10.111.81.3`) |
| D1: khôi phục bằng tự động hóa | ≈ 17 giây (`recreate r1` + `deploy.py` + `verify.py --save` → `RESULT: PASS`) |

---

## 1. Script sao lưu `backup.py`

### 1.1. Đã làm gì

Viết `scripts/backup.py` để tự động SSH vào từng router trong `inventory.yaml`, lấy `show running-config` và lưu ra file theo định dạng `scripts/backups/<hostname>-<YYYYMMDD-HHMMSS>.cfg`. Script được chạy trước mỗi lần thay đổi cấu hình (và chạy lại sau khi cấu hình hoàn tất để lưu bản mới nhất).

### 1.2. Cách hoạt động

1. Đọc danh sách router từ `scripts/inventory.yaml` bằng hàm `load_routers` trong `scripts/devices.py`.
2. Tạo cấu hình kết nối Netmiko qua `connection()` (lấy mật khẩu từ biến môi trường `NET_PASS`, không lưu cứng mật khẩu trong mã nguồn).
3. Kết nối SSH tới từng router qua mạng `mgmt` (`172.20.81.11`, `.12`, `.13`), thực thi lệnh `show running-config`.
4. Tạo thư mục `scripts/backups/` nếu chưa tồn tại và ghi nội dung cấu hình vào file `<hostname>-<timestamp>.cfg`.
5. In trạng thái `[OK]` hoặc `[FAIL]` cho từng router; trả mã thoát `1` nếu có router bị lỗi.

Lệnh chạy trong container `netauto`:

```bash
docker exec da3-1181-netauto-1 python backup.py
```

### 1.3. Kết quả

Chạy `backup.py` ở hai thời điểm: trước khi chạy `deploy.py` (lúc `02:46:32` UTC, tức `09:46:32` UTC+7) và sau khi chạy `deploy.py` + `verify.py --save` (lúc `02:47:34` UTC, tức `09:47:34` UTC+7). Cả 3 router đều sao lưu thành công, tạo ra các file `.cfg` đúng quy ước đặt tên.

![Kết quả chạy backup.py và nội dung file backup](backup/1_backup_run.png)

---

## 2. Thử nghiệm D1: đứt link L13

### 2.1. Đã làm gì

Giả lập đứt kết nối trực tiếp `L13` giữa `R1-1181` và `R3-1181` bằng lệnh `docker network disconnect da3-1181_l13 da3-1181-r1-1` trong lúc `h1` đang ping liên tục tới `srv3` (`10.111.181.138`). Sau đó đo thời gian phát hiện trên `R1`, số gói ping bị mất, kiểm tra đường đi dự phòng bằng `traceroute`, kiểm tra web `srv3`, chạy `verify.py`, rồi khôi phục lại mạng.

### 2.2. Cách thực hiện

| Bước | Lệnh |
|---|---|
| 1. Kiểm tra trước sự cố | `show ip ospf neighbor`, `show ip route 10.111.181.128/26` trên `R1`, `traceroute` và `wget` từ `h1` |
| 2. Ping liên tục `h1 → srv3` | `docker exec da3-1181-h1-1 ping 10.111.181.138` |
| 3. Theo dõi neighbor trên `R1` | `docker exec da3-1181-r1-1 vtysh -c "show ip ospf neighbor"` (lặp mỗi 0.5 giây) |
| 4. Gây sự cố | `date +%T`, rồi `docker network disconnect da3-1181_l13 da3-1181-r1-1` |
| 5. Kiểm tra trong sự cố | `show ip route`, `traceroute`, `wget`, `verify.py` |
| 6. Khôi phục | `docker compose up -d --force-recreate --no-deps r1` → `deploy.py` → `verify.py --save` |

### 2.3. Diễn biến

| Giờ | Sự kiện |
|---|---|
| 09:47:52 | Trạng thái bình thường: `R1` có 2 neighbor Full (`10.111.81.2` và `10.111.81.3`); `traceroute h1 → srv3` đi thẳng qua `R1 → R3` (3 hop, `ttl=62`) |
| 09:47:57.643 | Thực thi `docker network disconnect da3-1181_l13 da3-1181-r1-1` |
| 09:47:57.669 | Neighbor `10.111.81.3` (`R3`) biến mất khỏi `show ip ospf neighbor` trên `R1` |
| 09:47:57 – 09:47:58 | Gói ping `seq=5` bị mất; từ `seq=6` (`09:47:58.707`) ping thông lại với `ttl=61` |
| 09:48:12 | Route tới LAN3 (`10.111.181.128/26`) trên `R1` đã đổi sang `10.11.81.2` (`R2`, metric 30); `traceroute` đi qua 4 hop (`R1 → R2 → R3 → srv3`), `wget` vẫn trả về trang web `"Nhom 1181"` |
| 09:48:13 | `verify.py` báo `RESULT: FAIL` ở mục OSPF Full neighbors của `r1` (`missing ['10.111.81.3']`) |
| 09:48:16 | Thử `docker network connect --ip 10.11.81.9` gặp xung đột route OSPF `10.11.81.8/29 via 10.11.81.2` đã học qua `R2`, nên khôi phục bằng `docker compose up -d --force-recreate --no-deps r1` + `deploy.py` + `verify.py --save` |

**Trước sự cố:** `R1` có đủ 2 neighbor Full, route tới LAN3 đi trực tiếp qua `10.11.81.10` (`eth1`), `traceroute` mất 3 hop.

![Trạng thái trước sự cố D1](D1/1_truoc_su_co.png)

**Ngắt link L13 và thời điểm phát hiện:** Ngay sau khi chạy `docker network disconnect` lúc `09:47:57.643`, đến lần kiểm tra lúc `09:47:57.669` thì neighbor `10.111.81.3` đã biến mất khỏi `R1` (dưới 1 giây).

![Ngắt link L13 và phát hiện trên R1](D1/2_ngat_L13_va_phat_hien.png)

**Mất kết nối trong lúc chuyển mạch:** Chỉ mất đúng 1 gói (`seq=5`), sau đó `seq=6` thông lại ngay với `ttl` giảm từ `62` xuống `61` do đi vòng thêm 1 router (`R2`).

![Ping h1 tới srv3 chỉ mất 1 gói](D1/3_ping_mat_1_goi.png)

**Đường dự phòng và dịch vụ web:** `R1` cập nhật route tới LAN3 qua `10.11.81.2` (`R2`, metric tăng từ 20 lên 30), `traceroute` đi theo `10.111.181.1 → 10.11.81.2 → 10.11.81.18 → 10.111.181.138`, và `wget` vẫn tải được trang `"Nhom 1181"`.

![Đường dự phòng qua R2](D1/4_duong_du_phong.png)

**Kết quả `verify.py` trong lúc sự cố:** Báo `RESULT: FAIL` đúng ở mục neighbor trên `r1` (`missing ['10.111.81.3']`); các route tới loopback và LAN vẫn `PASS` nhờ đường dự phòng qua `R2`.

![verify.py báo FAIL khi đứt L13](D1/5_verify_fail.png)

**Khôi phục mạng:** Tái tạo `r1` và chạy lại `deploy.py` + `verify.py --save` trong khoảng 17 giây, đạt `18/18 PASS` (`RESULT: PASS`).

![Khôi phục R1 và verify PASS](D1/6_khoi_phuc_pass.png)

### 2.4. Kết quả đo và giải thích

| Đại lượng | Kết quả | Cách tính |
|---|---|---|
| Thời gian phát hiện trên R1 | < 1 giây (≈ 0.03 giây) | `09:47:57.643` → `09:47:57.669` |
| Thời gian mất kết nối | 1 gói ≈ 1 giây | Thiếu `seq=5` giữa `seq=4` và `seq=6` |
| Thời gian khôi phục bằng tự động hóa | ≈ 17 giây | `recreate r1` + `deploy.py` + `verify.py --save` |

**Vì sao dịch vụ vẫn chạy qua đường dự phòng:**
- Khi `docker network disconnect` gỡ interface `eth1` (link `L13`) khỏi `R1`, nhân Linux báo trạng thái link down ngay lập tức cho FRR (`zebra` → `ospfd`), không cần chờ hết Dead Interval 40 giây.
- `R1` lập tức xóa quan hệ neighbor với `R3`, cập nhật Router LSA và tính lại cây đường đi ngắn nhất (SPF). Do còn đường `R1 → R2 → R3` (tổng metric 30), OSPF cài route mới tới LAN3 (`10.111.181.128/26`) qua `R2` (`10.11.81.2`), giúp `h1` tiếp tục truy cập `srv3` bình thường.

### 2.5. So sánh D1 và D3

- **D1 (đứt link L13):** Sự cố xảy ra ở tầng liên kết (interface bị gỡ khỏi container), kernel phát hiện link down tức thì nên thời gian phát hiện **< 1 giây** và chỉ mất **1 gói ping** trước khi OSPF chuyển sang đường dự phòng `R1 → R2 → R3`.
- **D3 (pause R2):** Container `R2` bị đóng băng tiến trình (control plane dừng) nhưng interface vẫn còn UP, nên `R1` không nhận được tín hiệu link down mà phải chờ hết **OSPF Dead Interval (40 giây)** mới phát hiện (≈ 35 giây). Đồng thời `R2` là đường đi tới `h2` (`LAN2`) không có đường thay thế nếu không đi qua `R2`, nên mất kết nối hoàn toàn cho tới khi `unpause`.
