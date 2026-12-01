# stable-trader
- 스테이블코인 자동거래


## exe 파일 생성
```
# pyinstaller 패키지 설치
pip install pyinstaller
# trader.exe 패키징
python.exe -m PyInstaller --noconfirm --onefile --console --clean --name "trader" "c:\Workspace\stable-trader\trader_bithum_gen.py"
# StatsView.exe 패키징징
python.exe -m Pyinstaller --noconfirm --onefile --console --clean --name "StatsView" --add-data "stats_view.py;." --copy-metadata streamlit --collect-all streamlit run_stats.py
```

## 프로젝트 루트폴더에 .env 파일 생성 및 설정
```
BITHUMB_ACCESS_KEY="Your key"
BITHUMB_SECRET_KEY="Your key"
BITHUMB_API_URL="https://api.bithumb.com"
BITHUMB_ALLOW_TRADE_AMOUNT="1_000_000"
BITHUMB_ORDER_COIN_CNT="1_000"
BITHUMB_PROFIT="2"
BITHUMB_FEE_RATE="0.0004"
BITHUMB_CCI_SIGNAL="-150"
BITHUMB_RSI_BID_SIGNAL="30"
BITHUMB_RSI_ASK_SIGNAL="50"
BITHUMB_TELEGRAM_TOKEN="Your token"
BITHUMB_TELEGRAM_CHAT_ID="Your chat id"
BITHUMB_CIRCUIT_BREAKER="false"
BITHUMB_USE_AVG_PRICE="true"
BITHUMB_CCI_SOAR_SIGNAL="100"
BITHUMB_CCI_BREAK_SIGNAL="100"

UPBIT_ACCESS_KEY="Your key"
UPBIT_SECRET_KEY="Your key"
UPBIT_API_URL="https://api.upbit.com"
UPBIT_ALLOW_TRADE_AMOUNT="1_000_000"
UPBIT_ORDER_COIN_CNT="1_000"
UPBIT_PROFIT="2"
UPBIT_FEE_RATE="0.0004"
UPBIT_CCI_SIGNAL="-150"
UPBIT_RSI_BID_SIGNAL="30"
UPBIT_RSI_ASK_SIGNAL="50"
UPBIT_TELEGRAM_TOKEN="Your token"
UPBIT_TELEGRAM_CHAT_ID="Your chat id"
UPBIT_CIRCUIT_BREAKER="false"
UPBIT_USE_AVG_PRICE="true"
UPBIT_CCI_SOAR_SIGNAL="100"
UPBIT_CCI_BREAK_SIGNAL="100"

COINONE_ACCESS_KEY="Your key"
COINONE_SECRET_KEY="Your key"
COINONE_API_URL="https://api.coinone.co.kr"
COINONE_ALLOW_TRADE_AMOUNT="1_000_000"
COINONE_ORDER_COIN_CNT="1_000"
COINONE_PROFIT="2"
COINONE_FEE_RATE="0.0004"
COINONE_CCI_SIGNAL="-150"
COINONE_RSI_BID_SIGNAL="30"
COINONE_RSI_ASK_SIGNAL="50"
COINONE_TELEGRAM_TOKEN="Your token"
COINONE_TELEGRAM_CHAT_ID="Your chat id"
COINONE_CIRCUIT_BREAKER="false"
COINONE_USE_AVG_PRICE="true"
COINONE_CCI_SOAR_SIGNAL="100"
COINONE_CCI_BREAK_SIGNAL="100"

```
## pip 설치 패키지 리스트 만들기
```
pip freeze > requirements.txt
```
## 로컬 환경 설정
```
pip install -r requirements.txt
```

## AWS EC2 Ubuntu 서버 설정 방법
### 빗썸 API 허용 IP 설정
[빗썸 API 관리페이지](https://www.bithumb.com/react/api-support/management-api)

### 기본 세팅
- 한국 기준으로 서버 시간 설정
```
sudo ln -sf /usr/share/zoneinfo/Asia/Seoul /etc/localtime
```
- 패키지 목록 업데이트
```
sudo apt update
```
- 패키지 목록 업그레이드
```
sudo apt upgrade
```
- pip3 설치
```
sudo apt install python3-pip
```
### 레포지토리 가져오기
- Public
```
git clone https://github.com/joybug/stable-trader.git
```
- Private
```
# 1. SSH 키 생성
  ssh-keygen -t ed25519 -C "your@email.com"

# 2. SSH 키 확인
  cat ~/.ssh/id_ed25519.pub

# 3. GitHub에 SSH 키 등록
  Settings > SSH and GPG keys (  https://github.com/settings/keys ) 에 SSH  키 등록

# 4. SSH로 clone
  git clone  git@github.com:joybug/copy-mon.git

```
### 서버에서 라이브러리 설치
```
pip3 install -r requirements.txt
```
### .env 파일 만들고 API KEY 넣기
```
vi .env
```

### 명령어
- 현재 경로 상세 출력
```
ls -al
```
- 경로 이동
```
cd 경로
```
- vim 에디터로 파일 열기
```
vim trader_bithum_gen.py
```
- vim 에디터 입력: i
- vim 에디터 저장: ESC + wq!

### 실행하기
- 그냥 실행
```
python3 trader_bithum_gen.py
```
- 백그라운드 실행
```
nohup python3 -u trader_bithum_gen.py > output.log 2>&1 &
```
- 로그 보기
```
tail -f output.log
```
- 실행 확인
```
ps ax | grep .py
```
- 종료하기
```
kill -9 PID
ex. kill -9 13586
```

## License
Copyright (c) 2026 joybug.  
This project is licensed under the [PolyForm Noncommercial License 1.0.0](https://polyformproject.org/licenses/noncommercial/1.0.0).  
개인 및 비상업적 목적의 자유로운 사용과 수정을 허용하나, 상업적 판매 및 영리 목적의 이용은 엄격히 금지됩니다.



