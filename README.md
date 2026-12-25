# Đồ án 3 - Tự động hóa mạng trên nền container

CSC11004 - Nhóm 1181

## 1. Thông tin nhóm

| Thành viên | MSSV |
|---|---|
| Huỳnh Minh Thuận | 24120459 |
| Huỳnh Bá Thi | 24120251 |
| Nguyễn Trần Minh Trí | 24120471 |

- Mã nhóm `K = 1181`
- `X = 11`, `Y = 81`
- Project Compose: `da3-1181`
- Router: `R1-1181`, `R2-1181`, `R3-1181`

Dự án dựng 7 container (r1, r2, r3, h1, h2, srv3, netauto) và 7 mạng Docker.
FRRouting chạy OSPF area 0; netauto dùng Python, Netmiko, Jinja2 và PyYAML để
render, triển khai, kiểm tra và sao lưu cấu hình.

## 2. Yêu cầu môi trường

- Docker Engine 28 trở lên.
- Docker Compose v2.
- Quyền chạy Docker trên máy.
- Không lưu mật khẩu router trong project hoặc Git.

Kiểm tra:

```bash
docker version
docker compose version
```

## 3. Cấu trúc thư mục

```text
compose.yaml
router/
netauto/
web/
scripts/
  inventory.yaml
  deploy.py
  verify.py
  backup.py
  devices.py
  templates/router.j2
  backups/
docs/
report/
  img/
  main.tex
  content/content.tex
README.md
```

## 4. Bảng địa chỉ nhóm 1181

| Mạng | Subnet | Địa chỉ quan trọng |
|---|---|---|
| mgmt | 172.20.81.0/24 | netauto .10; R1 .11; R2 .12; R3 .13 |
| l12 | 10.11.81.0/29 | R1 .1; R2 .2; gateway .6 |
| l13 | 10.11.81.8/29 | R1 .9; R3 .10; gateway .14 |
| l23 | 10.11.81.16/29 | R2 .17; R3 .18; gateway .22 |
| lan1 | 10.111.181.0/26 | R1 .1; h1 .10; gateway .62 |
| lan2 | 10.111.181.64/26 | R2 .65; h2 .74; gateway .126 |
| lan3 | 10.111.181.128/26 | R3 .129; srv3 .138; gateway .190 |

Loopback:

- R1: `10.111.81.1/32`, router ID `10.111.81.1`
- R2: `10.111.81.2/32`, router ID `10.111.81.2`
- R3: `10.111.81.3/32`, router ID `10.111.81.3`

## 5. Xử lý xung đột subnet Docker

Nếu Docker báo `Pool overlaps with other one on this address space`, kiểm tra:

```bash
docker network ls
docker network inspect <network-name>
```

Subnet bắt buộc của project là `172.20.81.0/24`. Không xóa mạng của project
khác hoặc mạng đang được container sử dụng chỉ để làm project này chạy.
Chỉ xử lý mạng riêng, chưa gắn container và thực sự gây xung đột, sau khi đã
xác nhận chủ sở hữu. Thông thường cần loại bỏ mạng chưa sử dụng có subnet
chứa `172.20.81.0/24` trước khi `docker compose up -d`.

## 6. Dựng mô hình từ đầu

Từ thư mục project:

```bash
cd /home/thuan/Downloads/netauto-lab
export NET_PASS='<mat-khau-router>'

docker compose down
docker compose build
docker compose up -d
docker compose ps
docker network ls
```

Để tránh lưu mật khẩu trong shell history hoặc file, mật khẩu chỉ được truyền
qua biến môi trường `NET_PASS` trong phiên làm việc. `.env.example` không chứa
mật khẩu mặc định.

Kiểm tra định tuyến máy trạm và router:

```bash
docker compose exec h1 ip route
docker compose exec r1 ip route
docker compose exec r1 vtysh -c "show running-config"
```

Router không được còn Docker default route.

## 7. Sao lưu trước khi thay đổi

Container netauto mount thư mục `scripts` vào `/lab/scripts`.
Chạy script trong netauto:

```bash
docker compose exec netauto python backup.py
ls -lh scripts/backups
```

Nếu chạy từ laptop thay cho trong container, cần export NET_PASS và chạy:

```bash
export NET_PASS='<mat-khau-router>'
python3 scripts/backup.py
```

File backup có dạng `scripts/backups/<hostname>-<YYYYMMDD-HHMMSS>.cfg`.

## 8. Render và deploy

Chỉ xem cấu hình sinh ra:

```bash
docker compose exec netauto python deploy.py --dry-run
```

Triển khai thật:

```bash
docker compose exec netauto python deploy.py
```

`deploy.py` đọc `scripts/inventory.yaml`, render
`scripts/templates/router.j2`, SSH tới ba router và gửi cấu hình.
Chế độ deploy không chạy `write memory`. Nếu Netmiko trả dòng bắt đầu `%`,
script in `[FAIL]` và trả exit code khác 0.

Chạy lại liên tiếp để kiểm tra tính lặp:

```bash
docker compose exec netauto python deploy.py
docker compose exec netauto python deploy.py
```

## 9. Kiểm tra và lưu

```bash
docker compose exec netauto python verify.py
docker compose exec netauto python verify.py --save
```

`verify.py` kiểm tra hostname, neighbor OSPF Full theo router ID và route OSPF
tới loopback/LAN. Nó thử lại khi OSPF chưa hội tụ. Kết quả mong đợi:

```text
RESULT: PASS
```

Với `--save`, cấu hình chỉ được lưu bằng `write memory` khi tất cả mục PASS.

## 10. Kiểm tra đầu-cuối

```bash
docker compose exec h1 ping -c 3 10.111.181.74
docker compose exec h1 wget -qO- http://10.111.181.138
docker compose exec h1 traceroute -n 10.111.181.138
```

Trang web phải có nội dung “Nhóm 1181”.

## 11. Thử nghiệm D2

Mô phỏng R1 mất cấu hình runtime do recreate:

```bash
docker exec da3-1181-r1-1 vtysh -c "show running-config"
date +%T
docker compose up -d --force-recreate --no-deps r1
docker exec da3-1181-r1-1 vtysh -c "show running-config"

date +%T
docker compose exec netauto python deploy.py
docker compose exec netauto python verify.py --save
```

Kết quả thực tế nhóm 1181:

- Running-config R1 trước recreate lúc 12:41:32 còn loopback và `router ospf`.
- Sau recreate lúc 12:41:47, running-config không còn loopback và `router ospf`.
- Quy trình bắt đầu lúc 12:41:51.
- `RESULT: PASS` lúc 12:42:14.
- Thời gian khôi phục bằng tự động hóa: **22,297 giây**.

Các ảnh bằng chứng được sao sang `report/img`:

- `1181_deploy_dry_run.png`
- `1181_deploy.png`
- `1181_verify_save.png`
- `1181_d2_r1_before_recreate.png`
- `1181_d2_r1_after_recreate.png`
- `1181_d2_deploy_verify.png`

Log/text tương ứng nằm trong `docs/deploy/` và `docs/D2/`.

## 12. Thư mục báo cáo

Báo cáo LaTeX nằm trong `report/`. Để build khi máy có TeX Live:

```bash
cd report
pdflatex main.tex
```

Phiên môi trường hiện tại chưa có `pdflatex`; ảnh và số liệu thực đã được
đưa vào report và cần build PDF trên máy có LaTeX.

## 13. Thứ tự nộp

Trước nộp:

1. Chạy `docker compose down`, sau đó làm lại từ mục 6.
2. Chạy backup, deploy, verify `--save`.
3. Chạy ba lệnh đầu-cuối.
4. Xóa `__pycache__`.
5. Kiểm tra không có mật khẩu trong file.
6. Nén project theo quy định đề bài.
