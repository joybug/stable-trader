import streamlit.web.cli as stcli
import os, sys

# PyInstaller가 의존성을 감지하도록 명시적 임포트
# (실제 실행 시에는 사용되지 않더라도 패키징 시 포함되도록 함)
import streamlit
import pandas
import util.dbutil
import util.utils

def resolve_path(path):
    if getattr(sys, 'frozen', False):
        basedir = sys._MEIPASS
    else:
        basedir = os.path.dirname(__file__)
    return os.path.join(basedir, path)

if __name__ == "__main__":
    # Streamlit 앱 실행 파일 경로 설정
    app_path = resolve_path("stats_view.py")
    
    # 커맨드 라인 인자 구성
    # sys.argv[0]은 스크립트 이름이므로 제외하고 나머지 인자를 전달
    # 예: StatsView.exe --server.port 8502 -> streamlit run stats_view.py --server.port 8502
    sys.argv = [
        "streamlit",
        "run",
        app_path,
        "--global.developmentMode=false",
        "--server.baseUrlPath=trader",
    ] + sys.argv[1:]
    
    sys.exit(stcli.main())
