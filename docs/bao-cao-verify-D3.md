# Báo cáo phần cá nhân: `verify.py` và thử nghiệm D3

- **Họ tên:** ……………………
- **MSSV:** ……………………
- **Mã nhóm:** K = 1181 (X = 11, Y = 81)
- **Phần phụ trách:** script kiểm tra `scripts/verify.py` (Phần C) và thử nghiệm D3 – control plane của R2 bị treo (Phần D)
- **Môi trường:** Docker Engine 29.10.2, FRRouting 8.4.4, chạy ngày 23/12/2026

## Tóm tắt kết quả

| Việc đã làm | Kết quả |
|---|---|
| `verify.py --save` khi mạng bình thường | 18/18 mục PASS, lưu cấu hình 3 router, mã thoát 0 |
| Ca cố ý sai LAN của r3 | FAIL đúng 2 mục liên quan, không lưu, mã thoát 1 |
| D3: R1 phát hiện R2 bị treo | ≈ 35 giây |
| D3: mất kết nối h1 → h2 | 45 gói ≈ 45 giây (R2 bị treo khoảng 60 giây) |
| D3: thông lại sau khi unpause | ≈ 20 giây |

---

## 1. Script kiểm tra `verify.py`

### 1.1. Đã làm gì

Viết script SSH vào ba router và so trạng thái thật với `inventory.yaml`. Mỗi router có 6 mục kiểm tra, tổng cộng 18 mục:

| Mục kiểm tra | Lệnh trên router | Điều kiện PASS |
|---|---|---|
| Hostname | `show running-config` | Trùng với inventory |
| Neighbor OSPF | `show ip ospf neighbor` | Tập router ID ở trạng thái Full **đúng bằng** tập router có chung link |
| Route tới loopback của 2 router còn lại (2 mục) | `show ip route ospf` | Có dòng `O>*` tới đúng prefix |
| Route tới LAN của 2 router còn lại (2 mục) | `show ip route ospf` | Có dòng `O>*` tới đúng prefix |

### 1.2. Làm như thế nào

1. **Tính trạng thái mong đợi từ inventory** (`build_expectations`). Mạng xuất hiện trên hai router là link, nên hai router đó phải là neighbor của nhau. Mạng chỉ có trên một router là LAN. Script không ghi cứng địa chỉ nào.
2. **Đọc trạng thái thật** (`check_router`). Script dùng Netmiko để SSH qua mạng mgmt, mật khẩu lấy từ biến môi trường `NET_PASS`. Output được tách bằng các hàm `parse_hostname`, `parse_full_neighbors` và `parse_ospf_routes`.
3. **So router ID, không đếm số lượng.** Nếu sai, script in rõ router ID nào thiếu hoặc thừa.
4. **Chỉ nhận route `O>*`.** Dấu `>` là route được chọn, dấu `*` là route đã nạp vào bảng chuyển tiếp.
5. **Thử lại để chờ OSPF hội tụ.** Mặc định thử trong 90 giây, mỗi lần cách nhau 10 giây; đổi được bằng `--timeout` và `--interval`.
6. **Trả kết quả.** In `RESULT: PASS` với mã thoát 0, hoặc `RESULT: FAIL` với mã thoát 1. Nếu không SSH được vào một router, router đó bị tính FAIL và các router khác vẫn được kiểm tra.
7. **Lưu có điều kiện.** Với `--save`, script chạy `write memory` trên ba router, chỉ khi kết quả là PASS.

Lệnh chạy (thư mục `scripts/` phải có sẵn trong `/lab` của container `netauto`):

```bash
docker compose exec netauto python verify.py          # chỉ kiểm tra
docker compose exec netauto python verify.py --save   # kiểm tra, PASS thì lưu
```

### 1.3. Kết quả

**a) Mạng bình thường, có `--save`.** Cả 18 mục PASS, ba router đều lưu được cấu hình, mã thoát 0.

![verify.py --save cho kết quả PASS](verify/1_pass_save.png)

**b) Ca cố ý sai.** Đổi LAN của r3 từ `10.111.181.128/26` thành `10.111.182.128/26`, trên một bản sao của inventory để không ảnh hưởng file gốc.

![Ca cố ý sai cho kết quả FAIL](verify/2_co_y_sai.png)

Chỉ có hai mục FAIL, đều là route tới LAN của r3 trên r1 và r2. Mục của r3 vẫn PASS, vì r3 chỉ kiểm tra route tới r1 và r2. Script không lưu cấu hình và trả mã thoát 1.

**c) Tự thử lại khi OSPF chưa hội tụ.** Chạy ngay sau khi deploy lên router vừa dựng lại, với `--interval 5` ([log đầy đủ](verify/thu_lai.log)):

```text
attempt 1: 15 check(s) failed, retrying in 5s ...
...
attempt 7: 15 check(s) failed, retrying in 5s ...
attempt 8: 10 check(s) failed, retrying in 5s ...
--- attempt 9 ---
...
RESULT: PASS
```

Script không báo FAIL sớm mà chờ khoảng 40 giây cho OSPF hội tụ, rồi PASS ở lần thứ 9.

### 1.4. Giới hạn

`verify.py` chỉ kiểm tra các mục đề yêu cầu. Script không phát hiện việc OSPF chạy nhầm trên mạng mgmt; muốn xem phải dùng `show ip ospf interface`.

---

## 2. Thử nghiệm D3: control plane của R2 bị treo

### 2.1. Đã làm gì

Dùng `docker pause` đóng băng toàn bộ tiến trình trong container R2, gồm cả FRR, trong lúc h1 ping liên tục tới h2 qua R2. Sau đó đo thời gian R1 phát hiện, thời gian mất kết nối và thời gian thông lại.

### 2.2. Làm như thế nào

Trước khi thử, `verify.py` cho kết quả PASS. OSPF dùng Hello 10 giây và Dead Interval 40 giây (xem bằng `show ip ospf interface`).

| Bước | Lệnh |
|---|---|
| 1. Ping liên tục h1 → h2 | `docker exec da3-1181-h1-1 ping 10.111.181.74` |
| 2. Theo dõi neighbor mỗi giây | `docker exec da3-1181-r1-1 vtysh -c "show ip ospf neighbor"` |
| 3. Gây sự cố | `date +%T`, rồi `docker pause da3-1181-r2-1` |
| 4. Khôi phục | `date +%T`, rồi `docker unpause da3-1181-r2-1` |
| 5. Kiểm tra lại | `verify.py` |

Các lệnh được chạy bằng một kịch bản Python, kịch bản này ghi giờ laptop vào từng dòng output. Neighbor được hỏi mỗi giây một lần nên thời gian phát hiện có sai số khoảng 1 giây.

### 2.3. Diễn biến

| Giờ | Sự kiện |
|---|---|
| 20:15:37 | Pause R2 |
| 20:15:41 | R2 đang `Paused`, traceroute h1 → h2 vẫn đi qua R2 |
| 20:16:12 | Gói ping cuối còn nhận được (`seq=39`) |
| 20:16:13 | R2 biến mất khỏi danh sách neighbor của R1 và R3 |
| 20:16:38 | Unpause R2 |
| 20:16:48 | R1 thấy R2 trở lại trạng thái Full |
| 20:16:58 | Ping thông lại (`seq=85`) |
| 20:17:12 | `verify.py` cho kết quả PASS |

**Trước sự cố:** R1 có hai neighbor Full, route tới LAN2 đi qua `10.11.81.2` (R2).

![Trạng thái trước sự cố](D3/1_truoc_su_co.png)

**Vừa pause:** R2 ở trạng thái `(Paused)` nhưng traceroute vẫn đi qua R2.

![R2 bị pause vẫn chuyển tiếp gói tin](D3/2_pause_van_chuyen_tiep.png)

**R1 phát hiện:** Dead Time giảm dần về 0, sau đó R2 biến mất khỏi danh sách.

![Neighbor R2 biến mất trên R1 và R3](D3/3_neighbor_R1_mat_R2.png)

**Mất kết nối:** R1 không còn route tới LAN2 (`Network not in table`), ping mất 100%.

![R1 mất route tới LAN2](D3/3_mat_ket_noi.png)

**Sau khi unpause:** R2 trở lại Full và route tới LAN2 có lại.

![Neighbor R2 trở lại](D3/4_neighbor_khoi_phuc.png)

![Route và traceroute sau khôi phục](D3/4_khoi_phuc.png)

**Toàn bộ quá trình ping:** `seq` nhảy từ 39 lên 85.

![Kết quả ping h1 tới h2](D3/4_ping_khoi_phuc.png)

**Kiểm tra lại bằng `verify.py`:** 18/18 mục PASS.

![verify.py sau thử nghiệm](D3/5_verify.png)

### 2.4. Kết quả đo

| Đại lượng | Kết quả | Cách tính |
|---|---|---|
| Thời gian phát hiện trên R1 | ≈ 35 giây | 20:15:37 → 20:16:13 |
| Ping còn thông sau khi pause | ≈ 35 giây | 20:15:37 → `seq=39` lúc 20:16:12 |
| Thời gian mất kết nối | 45 gói ≈ 45 giây | Thiếu `seq=40` đến `seq=84` |
| Ping thông lại sau khi unpause | ≈ 20 giây | 20:16:38 → `seq=85` lúc 20:16:58 |
| Thời gian khôi phục bằng tự động hóa | Không áp dụng | OSPF tự phục hồi, không cần chạy `deploy.py` |

Thời gian mất kết nối phụ thuộc vào thời gian treo R2. Ở lần đo này R2 bị treo khoảng 60 giây.

### 2.5. Giải thích

**Vì sao R2 vẫn chuyển tiếp gói tin khi FRR đã dừng?** FRR là control plane: trao đổi OSPF, tính đường đi rồi nạp route vào kernel. Kernel Linux là data plane: chuyển gói theo bảng định tuyến có sẵn. `docker pause` chỉ đóng băng tiến trình, còn kernel, interface và bảng định tuyến của R2 vẫn hoạt động.

**Vì sao sau khoảng 35 giây ping mới mất?** R2 không gửi Hello nữa. Khi Dead Interval 40 giây kết thúc, R1 và R3 xóa neighbor R2 rồi gỡ route tới LAN2. LAN2 chỉ nối vào R2 nên không có đường dự phòng. Kết quả nhỏ hơn 40 giây vì Hello cuối cùng đến trước lúc pause khoảng 5 giây.

**Vì sao unpause xong chưa thông ngay?** R2 phải lập lại quan hệ neighbor với R1 và R3, mất khoảng 10 giây. Route tới LAN2 xuất hiện lại sau đó khoảng 10 giây nữa. Cùng thời điểm này, R3 thấy vai trò của R2 đổi từ DROther sang Backup, nên phần trễ thêm có thể do bầu lại DR/BDR; nguyên nhân này chưa được kiểm chứng riêng.

### 2.6. Kết luận

Ở D3, link và interface vẫn hoạt động nên R1 không có dấu hiệu vật lý nào để biết R2 bị treo, chỉ có thể chờ hết Dead Interval. Vì vậy thời gian phát hiện lên tới khoảng 35 giây. Trong thời gian đó dịch vụ vẫn chạy nhờ data plane của R2 còn hoạt động.

*Phần so sánh D1 với D3 sẽ bổ sung khi có số liệu D1 của nhóm.*

---

## 3. File bằng chứng

| File | Nội dung |
|---|---|
| `verify/commands.log` | Output của `verify.py`: ca PASS và ca cố ý sai |
| `verify/thu_lai.log` | Output `verify.py` tự thử lại đến khi PASS |
| `D3/ping.log` | Toàn bộ ping h1 → h2, có giờ |
| `D3/neighbor.log` | Neighbor R2 nhìn từ R1 và R3, mỗi giây một dòng |
| `D3/commands.log` | Các lệnh và output trong thử nghiệm D3 |
