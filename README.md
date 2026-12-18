ĐỒ ÁN 3 – TỰ ĐỘNG HÓA MẠNG TRÊN NỀN CONTAINER

Môn học: CSC11004 – Mạng máy tính nâng cao

Mã nhóm: 1181

X: 11

Y: 81
1. Thông tin nhóm
STT	MSSV
1	24120459
2	24120251
3	24120471
2. Giới thiệu dự án

Dự án xây dựng mô hình mạng gồm 3 router, 3 máy trạm và 1 máy điều khiển bằng Docker Compose.

Ba router sử dụng FRRouting (FRR) để định tuyến động bằng giao thức OSPF. Máy netauto sử dụng Python, Netmiko và Jinja2 để tự động cấu hình, kiểm tra và sao lưu hệ thống mạng.

Các chức năng chính:

    Xây dựng mô hình mạng bằng Docker Compose.
    Cấu hình địa chỉ IP và hostname cho các thiết bị.
    Tự động cấu hình OSPF bằng Python và Jinja2.
    Kiểm tra trạng thái router và OSPF neighbor.
    Sao lưu cấu hình router.
    Kiểm tra kết nối giữa các mạng LAN.
    Thử nghiệm sự cố và khôi phục hệ thống.

3. Công nghệ sử dụng
Công nghệ	Chức năng
Docker Engine	Chạy các container
Docker Compose v2	Quản lý mô hình mạng
FRRouting 8.4.4	Định tuyến OSPF
Python	Tự động hóa mạng
Netmiko	Kết nối SSH đến router
Jinja2	Sinh cấu hình router
PyYAML	Đọc inventory YAML
Alpine Linux	Máy trạm h1, h2
Nginx	Web server srv3
4. Cấu trúc thư mục
text

DA3-1181/
│
├── compose.yaml
├── README.md
│
├── router/
│   └── FRRouting source
│
├── netauto/
│   └── Python automation environment
│
├── web/
│   └── index.html
│
└── scripts/
    ├── inventory.yaml
    ├── deploy.py
    ├── verify.py
    ├── backup.py
    │
    ├── templates/
    │   └── router.j2
    │
    └── backups/

5. Bảng địa chỉ IP
5.1. Địa chỉ các mạng Docker
Mạng	Subnet	Gateway
mgmt	172.20.81.0/24	172.20.81.254
l12	10.11.81.0/29	10.11.81.6
l13	10.11.81.8/29	10.11.81.14
l23	10.11.81.16/29	10.11.81.22
lan1	10.111.181.0/26	10.111.181.62
lan2	10.111.181.64/26	10.111.181.126
lan3	10.111.181.128/26	10.111.181.190
5.2. Địa chỉ thiết bị
Thiết bị	Interface	Địa chỉ IP
netauto	mgmt	172.20.81.10
R1	mgmt	172.20.81.11
R1	l12	10.11.81.1
R1	l13	10.11.81.9
R1	lan1	10.111.181.1
R1	loopback	10.111.81.1/32
R2	mgmt	172.20.81.12
R2	l12	10.11.81.2
R2	l23	10.11.81.17
R2	lan2	10.111.181.65
R2	loopback	10.111.81.2/32
R3	mgmt	172.20.81.13
R3	l13	10.11.81.10
R3	l23	10.11.81.18
R3	lan3	10.111.181.129
R3	loopback	10.111.81.3/32
h1	lan1	10.111.181.10
h2	lan2	10.111.181.74
srv3	lan3	10.111.181.138
6. Yêu cầu môi trường

Trước khi triển khai, cần cài đặt:

    Docker Engine phiên bản 28 trở lên.
    Docker Compose v2.
    Bộ mã nguồn netauto-lab.
    Python và các thư viện Netmiko, Jinja2, PyYAML.

Kiểm tra Docker:
bash

docker version
docker compose version

7. Hướng dẫn triển khai
Bước 1: Clone hoặc tải source code

Mở Terminal tại thư mục chứa dự án.
Bước 2: Khai báo mật khẩu router

Trên macOS/Linux:
bash

export NET_PASS='your_router_password'

Thay your_router_password bằng mật khẩu sử dụng trong bộ lab.

Không lưu mật khẩu trực tiếp vào source code hoặc Git repository.
Bước 3: Build Docker images
bash

docker compose build

Bước 4: Khởi động mô hình mạng
bash

docker compose up -d

Bước 5: Kiểm tra container
bash

docker compose ps

Yêu cầu có đủ 7 service:

    r1
    r2
    r3
    h1
    h2
    srv3
    netauto

Bước 6: Kiểm tra mạng Docker
bash

docker network ls

Kiểm tra đủ 7 mạng:
text

da3-1181_mgmt
da3-1181_l12
da3-1181_l13
da3-1181_l23
da3-1181_lan1
da3-1181_lan2
da3-1181_lan3

Bước 7: Kiểm tra định tuyến

Kiểm tra default route của h1:
bash

docker compose exec h1 ip route

Kiểm tra default route của h2:
bash

docker compose exec h2 ip route

Kiểm tra default route của srv3:
bash

docker compose exec srv3 ip route

Kiểm tra routing table của router:
bash

docker compose exec r1 ip route
docker compose exec r2 ip route
docker compose exec r3 ip route

Router không được có default route do Docker tạo.
8. Tự động cấu hình mạng
Bước 1: Kiểm tra inventory

File:
text

scripts/inventory.yaml

File này chứa hostname, management IP, loopback, Router ID và các interface của từng router.
Bước 2: Kiểm tra template

File:
text

scripts/templates/router.j2

Template sử dụng Jinja2 để sinh cấu hình FRRouting dựa trên dữ liệu inventory.
Bước 3: Sao lưu cấu hình trước khi thay đổi
bash

python3 scripts/backup.py

Cấu hình được lưu trong:
text

scripts/backups/

Bước 4: Xem trước cấu hình
bash

python3 scripts/deploy.py --dry-run

Lệnh này chỉ hiển thị cấu hình được sinh ra, không triển khai lên router.
Bước 5: Triển khai cấu hình
bash

python3 scripts/deploy.py

Script kết nối SSH đến R1, R2, R3 và triển khai cấu hình OSPF.

Cấu hình được áp dụng nhưng chưa lưu vào startup-config.
Bước 6: Kiểm tra cấu hình
bash

python3 scripts/verify.py

Nếu tất cả điều kiện đạt yêu cầu, kết quả hiển thị:
text

RESULT: PASS

Nếu có lỗi, script hiển thị:
text

RESULT: FAIL

Bước 7: Lưu cấu hình khi PASS
bash

python3 scripts/verify.py --save

Chỉ khi cả ba router vượt qua các điều kiện kiểm tra, chương trình mới lưu cấu hình.
9. Kiểm tra kết nối đầu-cuối
9.1. Ping từ h1 đến h2
bash

docker compose exec h1 ping -c 3 10.111.181.74

9.2. Truy cập web server srv3
bash

docker compose exec h1 wget -qO- http://10.111.181.138

Kết quả mong đợi có nội dung:
text

Nhóm 1181

9.3. Traceroute từ h1 đến srv3
bash

docker compose exec h1 traceroute -n 10.111.181.138

Dựa vào kết quả traceroute để xác định đường đi của gói tin qua các router.
10. Thử nghiệm sự cố và khôi phục
D1 – Đứt link L13

Gây sự cố:
bash

date +%T
docker network disconnect da3-1181_l13 da3-1181-r1-1

Theo dõi OSPF neighbor trên R1:
bash

docker compose exec r1 vtysh -c "show ip ospf neighbor"

Theo dõi kết nối và thực hiện traceroute để xác định đường đi dự phòng.
D2 – Tái triển khai R1

Gây sự cố:
bash

date +%T
docker compose up -d --force-recreate --no-deps r1

Kiểm tra cấu hình trước khi triển khai lại:
bash

docker compose exec r1 vtysh -c "show running-config"

Khôi phục bằng tự động hóa:
bash

python3 scripts/deploy.py
python3 scripts/verify.py --save

D3 – Pause R2

Gây sự cố:
bash

date +%T
docker pause da3-1181-r2-1

Theo dõi OSPF neighbor trên R1 và ping từ h1 đến h2.

Khôi phục:
bash

docker unpause da3-1181-r2-1

Sau đó kiểm tra trạng thái OSPF và kết nối.

Ghi nhận riêng thời gian phát hiện, số gói ping mất và thời gian khôi phục theo yêu cầu đề bài.
11. Dừng hệ thống

Dừng và xóa container, network của project:
bash

docker compose down

Khởi động lại:
bash

docker compose up -d

Lưu ý: Cấu hình FRR nằm trong container nên khi tái tạo router, cấu hình đã triển khai trước đó có thể bị mất. Cần chạy lại quy trình backup, deploy và verify phù hợp.
