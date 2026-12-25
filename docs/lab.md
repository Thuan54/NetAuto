# Đồ án 3: Tự động hóa mạng trên nền container – CSC11004

Mỗi nhóm 3 sinh viên dựng một mạng gồm 3 router, 3 máy trạm và 1 máy điều khiển bằng Docker Compose, rồi viết script Python để cấu hình, kiểm tra, sao lưu và khôi phục mạng khi có sự cố. Địa chỉ IP và tên router tính từ MSSV, nên mỗi nhóm có một cấu hình riêng.

---

## Nhóm và mã nhóm

### Quy định về nhóm

- Mỗi nhóm 3 sinh viên, làm chung một thư mục dự án. Nên quản lý thư mục này bằng Git (repository để private) để cả nhóm cùng sửa và thấy được đóng góp của từng người.
- Mọi thành viên phải hiểu toàn bộ dự án, không chỉ phần mình làm. Khi vấn đáp, giảng viên hỏi ngẫu nhiên bất kỳ phần nào.

### Mã nhóm

Mã nhóm **K** là tổng 4 chữ số cuối của MSSV các thành viên. Nếu tổng có 5 chữ số thì chỉ giữ 4 chữ số cuối; nếu ít hơn 4 chữ số thì thêm số 0 ở đầu. Viết K = `abcd`, khi đó **X = ab** và **Y = cd** (bỏ số 0 ở đầu), nên X và Y luôn nằm trong khoảng 0–99.

**Ví dụ:** nhóm gồm 22120123, 22120145 và 22120188. Tổng 4 chữ số cuối là 0123 + 0145 + 0188 = 456, nên K = 0456, X = 4, Y = 56. Một nhóm khác có tổng 5678 + 6789 + 7890 = 20357 thì K = 0357. Mọi ví dụ trong đề dùng K = 0456.

K xuất hiện trong tên project Compose (`da3-K`), hostname router (`R1-K`) và trang web, nên mọi output đều cho thấy bài của nhóm nào.

---

## Sơ đồ mạng và địa chỉ

Ba router chạy FRRouting nối với nhau thành tam giác qua ba link L12, L13, L23 và chạy OSPF. Mỗi router có một mạng LAN với một máy trạm; srv3 là web server. Máy netauto chỉ nằm trong mạng mgmt và SSH vào ba router qua mạng này; máy trạm không nối vào mgmt.

```mermaid
flowchart TB
    netauto["netauto<br/>Python, Netmiko · .10"]
    R1["R1-K<br/>FRR · mgmt .11"]
    R2["R2-K<br/>FRR · mgmt .12"]
    R3["R3-K<br/>FRR · mgmt .13"]
    h1["h1<br/>alpine · máy trạm"]
    h2["h2<br/>alpine · máy trạm"]
    srv3["srv3<br/>nginx · web server"]

    netauto -. "mgmt 172.20.Y.0/24" .-> R1
    netauto -.-> R2
    netauto -.-> R3
    R1 --- |"L12 · 10.X.Y.0/29"| R2
    R1 --- |"L13 · 10.X.Y.8/29"| R3
    R2 --- |"L23 · 10.X.Y.16/29"| R3
    R1 --- |LAN1| h1
    R2 --- |LAN2| h2
    R3 --- |LAN3| srv3
```

*Mô hình đồ án · 7 container, 7 mạng Docker. Ba router nối tam giác, netauto quản trị cả ba qua mạng mgmt (nét đứt).*

Mỗi link và mỗi LAN là một mạng Docker riêng. Docker luôn dành một địa chỉ trong mỗi mạng làm gateway của bridge; router và máy trạm không dùng địa chỉ này. Vì vậy link dùng mạng `/29` thay vì `/30`.

| Mạng Docker | Công thức | Ví dụ K = 0456 | Các địa chỉ trong mạng |
|---|---|---|---|
| `mgmt` | 172.20.Y.0/24 | 172.20.56.0/24 | netauto .10, R1 .11, R2 .12, R3 .13, gateway .254 |
| `l12` (R1–R2) | 10.X.Y.0/29 | 10.4.56.0/29 | R1 .1, R2 .2, gateway .6 |
| `l13` (R1–R3) | 10.X.Y.8/29 | 10.4.56.8/29 | R1 .9, R3 .10, gateway .14 |
| `l23` (R2–R3) | 10.X.Y.16/29 | 10.4.56.16/29 | R2 .17, R3 .18, gateway .22 |
| `lan1` (R1) | 10.(100+X).(100+Y).0/26 | 10.104.156.0/26 | R1 .1, h1 .10, gateway .62 |
| `lan2` (R2) | 10.(100+X).(100+Y).64/26 | 10.104.156.64/26 | R2 .65, h2 .74, gateway .126 |
| `lan3` (R3) | 10.(100+X).(100+Y).128/26 | 10.104.156.128/26 | R3 .129, srv3 .138, gateway .190 |

| Router | Hostname | Loopback (/32) | Ví dụ K = 0456 |
|---|---|---|---|
| R1 | R1-K | 10.(100+X).Y.1 | R1-0456, 10.104.56.1 |
| R2 | R2-K | 10.(100+X).Y.2 | R2-0456, 10.104.56.2 |
| R3 | R3-K | 10.(100+X).Y.3 | R3-0456, 10.104.56.3 |

---

## Môi trường

| Thành phần | Yêu cầu |
|---|---|
| Docker | Docker Engine 28 trở lên và Docker Compose v2 (kiểm tra bằng `docker version`) |
| Mã nguồn có sẵn | Bộ `netauto-lab` của bài lab Network Automation: thư mục `router/` (FRRouting 8.4.4 trên Ubuntu 24.04), `netauto/` (Python, Netmiko, Jinja2, PyYAML) và file `devices.py` |
| Máy trạm | Image `alpine:3.20` cho h1, h2; `nginx:1.27-alpine` cho srv3 |
| Router | Quyền `NET_ADMIN`, `NET_RAW`, `SYS_ADMIN` và `net.ipv4.ip_forward: 1`, như `compose.yaml` của bộ lab |

---

## Yêu cầu bắt buộc

Mọi nhóm làm đủ 4 phần dưới đây. Được dùng lại thư mục `router/`, `netauto/` và file `devices.py` của bộ `netauto-lab` (xem mục Môi trường). Mỗi phần ghi rõ cần làm gì và cần bằng chứng nào trong báo cáo.

### Phần A — Dựng mô hình bằng container

1. Viết `compose.yaml` với tên project `da3-K` (ví dụ `name: da3-0456`), gồm 7 service: `r1`, `r2`, `r3` (image router của bộ lab), `h1`, `h2` (image `alpine:3.20`), `srv3` (image `nginx:1.27-alpine`) và `netauto`; cùng 7 mạng với subnet và gateway đúng bảng địa chỉ. Mỗi container có địa chỉ cố định (`ipv4_address`).
2. Hostname của router đặt bằng khóa `hostname:` trong `compose.yaml` (ví dụ `R1-0456`). FRR lấy tên này làm tên router.
3. Mỗi mạng link và LAN có tùy chọn `com.docker.network.bridge.gateway_mode_ipv4: nat-unprotected`. Thiếu tùy chọn này, Docker 28 trở lên chặn gói tin đi qua router tới container ở mạng khác.
4. Router không có default route: khi khởi động, router xóa default route mà Docker tự thêm, ví dụ `command: sh -c "ip route del default; exec /start.sh"`. Nếu còn default route, khi thiếu route OSPF gói tin sẽ đi tắt qua Docker host thay vì bị bỏ.
5. h1, h2, srv3 có quyền `NET_ADMIN`. Khi khởi động, mỗi container đổi default route sang địa chỉ LAN của router, ví dụ `ip route replace default via 10.104.156.1` trên h1.
6. srv3 phục vụ một trang `index.html` có dòng "Nhóm K", gắn vào container bằng volume.
7. Mật khẩu router truyền qua biến môi trường `NET_PASS` như ở bài lab, không ghi trong bất kỳ file nào.
8. **Bằng chứng:** `docker compose ps`; `docker network ls`; `docker compose exec h1 ip route` (default route qua R1); `docker compose exec r1 ip route` (không có default route).

### Phần B — Cấu hình tự động

Quy trình thay đổi cấu hình: sao lưu (`backup.py`) → áp dụng (`deploy.py`) → kiểm tra (`verify.py`) → chỉ lưu khi kết quả PASS (`verify.py --save`). Không lưu không có nghĩa là cấu hình được hoàn tác: cấu hình đã áp dụng vẫn chạy cho tới khi được sửa lại hoặc router khởi động lại.

1. `scripts/inventory.yaml` chứa toàn bộ dữ liệu riêng của từng router: địa chỉ mgmt, hostname, loopback, LAN và các link. Script không ghi cứng địa chỉ nào.
2. Template Jinja2 sinh cấu hình cho mỗi router: interface `lo` với địa chỉ loopback; OSPF area 0 với router ID bằng địa chỉ loopback, chạy trên các link, LAN và loopback. OSPF không chạy trên mạng mgmt.
3. `scripts/deploy.py`: với `--dry-run` chỉ in cấu hình; khi chạy thật, đẩy cấu hình xuống ba router nhưng không lưu. Nếu router trả về dòng bắt đầu bằng `%`, script in `[FAIL]` kèm dòng lỗi và kết thúc với mã thoát khác 0.
4. Chạy `deploy.py` hai lần liền không gây lỗi.
5. **Bằng chứng:** output của `deploy.py --dry-run` và `deploy.py`; `show running-config` của ba router.

### Phần C — Kiểm tra và sao lưu

1. `scripts/verify.py` kiểm tra trên mỗi router: hostname đúng với inventory; các neighbor OSPF ở trạng thái Full đúng là những router có chung link (so router ID, không chỉ đếm số lượng); có route OSPF tới loopback và LAN của hai router còn lại. Mỗi mục in một dòng `[PASS]` hoặc `[FAIL]`. OSPF cần đến khoảng 40 giây để hội tụ nên script thử lại nhiều lần, cuối cùng in `RESULT: PASS` hoặc `RESULT: FAIL` và trả mã thoát 0 hoặc 1. Với `--save`, script lưu cấu hình trên ba router, chỉ khi kết quả là PASS.
2. `scripts/backup.py` lưu `show running-config` của từng router vào `scripts/backups/<hostname>-<thời gian>.cfg`; chạy trước mỗi lần thay đổi cấu hình.
3. Kiểm tra đầu-cuối từ máy trạm: h1 ping h2, h1 tải trang web trên srv3, và traceroute từ h1 tới srv3. Các lệnh chạy trên laptop, trong thư mục dự án (địa chỉ là ví dụ với K = 0456):

   ```bash
   docker compose exec h1 ping -c 3 10.104.156.74
   docker compose exec h1 wget -qO- http://10.104.156.138
   docker compose exec h1 traceroute -n 10.104.156.138
   ```

4. Ca kiểm tra cố ý sai: sửa sai một giá trị trong inventory (ví dụ LAN của r3) rồi chạy `verify.py`. Script phải báo FAIL đúng mục liên quan và trả mã thoát 1 (xem bằng `echo $?` trên macOS, Linux). Sau đó sửa lại inventory.
5. **Bằng chứng:** output của `verify.py --save` với `RESULT: PASS`; output của ca cố ý sai; danh sách file backup; output ba lệnh kiểm tra đầu-cuối (trang web phải có "Nhóm K") và giải thích đường đi trong traceroute.

### Phần D — Sự cố và khôi phục

Ba thử nghiệm làm lần lượt D1, D2, D3. Mỗi thử nghiệm ghi riêng các đại lượng sau, không gộp chung thành một "thời gian hội tụ":

- **Thời gian phát hiện:** từ lúc gây sự cố đến khi router thấy thay đổi, ví dụ neighbor biến mất khỏi `show ip ospf neighbor`.
- **Thời gian mất kết nối:** số gói ping bị mất, tính từ các số `icmp_seq` bị thiếu. Ping dùng chu kỳ mặc định 1 giây, nên số gói mất xấp xỉ số giây mất kết nối.
- **Thời gian khôi phục bằng tự động hóa:** từ lệnh đầu tiên của quy trình đến khi có `RESULT: PASS`.

Mốc thời gian ghi bằng `date +%T` trên laptop, ngay trước lệnh gây sự cố. Tên container và tên mạng dưới đây là ví dụ với K = 0456.

| Thử nghiệm | Cách làm | Bằng chứng cần nộp |
|---|---|---|
| **D1** Đứt link L13 | Ping liên tục h1 → srv3. Chạy `docker network disconnect da3-0456_l13 da3-0456-r1-1` | Thời gian phát hiện trên R1; số gói ping mất; traceroute h1 → srv3 trước và sau; output `verify.py`: mục nào FAIL, và vì sao dịch vụ vẫn chạy qua đường dự phòng |
| **D2** Tái triển khai R1 từ inventory/template | `docker compose up -d --force-recreate --no-deps r1`. Cấu hình FRR nằm trong container, không có volume, nên R1 mất cấu hình. Sau đó chạy `deploy.py` và `verify.py --save` | `show running-config` của R1 trước khi deploy (không còn `router ospf`); thời gian khôi phục bằng tự động hóa |
| **D3** Control plane của R2 bị treo | Ping liên tục h1 → h2 (đi qua R2). Chạy `docker pause da3-0456-r2-1`, theo dõi `show ip ospf neighbor` trên R1, rồi `docker unpause da3-0456-r2-1` | Thời gian phát hiện trên R1; ping h1 → h2 còn thông bao lâu sau khi pause, mất bao lâu, thông lại bao lâu sau khi unpause; giải thích vì sao R2 vẫn chuyển tiếp gói tin khi FRR đã dừng |

Cuối Phần D, so sánh cơ chế phát hiện và số liệu quan sát được giữa D1 và D3, rồi giải thích nguyên nhân.

---

## Bài nộp và vấn đáp

### Bài nộp

Một file nén tên `DA3-<K>-<MSSV1>-<MSSV2>-<MSSV3>.zip`, gồm:

1. Thư mục dự án (`compose.yaml`, `router/`, `netauto/`, `web/`, `scripts/`), không kèm `__pycache__` và không file nào chứa mật khẩu.
2. `README.md`: các lệnh để dựng mô hình, cấu hình và kiểm tra từ đầu, theo đúng thứ tự.
3. Báo cáo PDF gồm:
   - Trang bìa: họ tên, MSSV, mã nhóm K, giá trị X và Y.
   - Bảng địa chỉ của nhóm, đã thay số.
   - Phần A–D: giải thích ngắn cách làm và output bằng chứng (output phải thấy mã nhóm).
   - Bảng kết quả Phần D với các đại lượng đã đo.
   - Bảng phân công và tỷ lệ đóng góp (%) của từng thành viên, có cả nhóm xác nhận.

### Vấn đáp (10–15 phút mỗi nhóm)

- Nhóm chạy trên laptop, bắt đầu từ trạng thái đã `docker compose down`: dựng mô hình, chạy `deploy.py`, `verify.py` đến khi có `RESULT: PASS`, rồi ba lệnh kiểm tra đầu-cuối.
- Giảng viên có thể sửa một giá trị trong inventory hoặc gây một sự cố, rồi yêu cầu nhóm tìm và sửa.
- Mỗi thành viên trả lời ít nhất 2 câu hỏi cá nhân, về bất kỳ phần nào của dự án.
- Không chạy được mô hình khi vấn đáp thì chỉ được chấm dựa trên báo cáo, tối đa 50% điểm phần kỹ thuật.

---

## Thang điểm

Điểm cá nhân = điểm nhóm × hệ số vấn đáp của người đó (1.0; 0.8; 0.5 hoặc 0).

| Hạng mục | Điểm | Đạt tối đa khi |
|---|:--:|---|
| Phần A — Container | 2.5 | 7 container chạy; mạng, địa chỉ, hostname đúng mã nhóm; máy trạm có default route qua router, router không có default route; không file nào chứa mật khẩu |
| Phần B — Cấu hình tự động | 2.5 | Inventory đủ dữ liệu, script không ghi cứng địa chỉ; `--dry-run` đúng; đẩy cấu hình nhưng không lưu; phát hiện dòng lỗi `%`; chạy lại không lỗi |
| Phần C — Kiểm tra và sao lưu | 2.5 | `verify.py` kiểm tra đủ mục, có thử lại, mã thoát đúng, chỉ lưu khi PASS và báo đúng lỗi ở ca cố ý sai; backup đúng tên file; ba lệnh đầu-cuối thành công |
| Phần D — Sự cố và khôi phục | 1.5 | Đủ 3 thử nghiệm, đo đúng các đại lượng và giải thích đúng cơ chế |
| README và báo cáo | 1.0 | Làm lại được từ README; báo cáo rõ ràng, đủ bằng chứng |
| **Tổng** | **10** | |

## Quy định chống sao chép

- Phần có địa chỉ, tên project hoặc hostname không khớp mã nhóm được **0 điểm**.
- Output trong báo cáo phải khớp với file đã nộp; giảng viên có thể chạy lại khi vấn đáp.
- Được dùng lại code của bộ lab. Code tự viết giống nhóm khác bất thường (cùng lỗi, cùng chú thích) có thể bị 0 điểm sau khi đối chiếu vấn đáp.