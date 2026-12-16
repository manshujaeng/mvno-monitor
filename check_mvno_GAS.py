import json
import os
import requests
import time
import urllib.parse

URL = "https://www.mvnohub.kr/rest/product/search"

STATE_FILE = "known_mvno.json"

#TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
#TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
tele_msg = ""
MAX_MESSAGE_LENGTH = 4000

def send_telegram(message: str):
    #텔레그램이 안될경우 GAS를 사용하여 메시지를 전송
    #GAS_URL = 'https://script.google.com/macros/s/여기에_웹앱_ID/exec'
    GAS_URL = 'https://script.google.com/macros/s/AKfycbxfbVC_3xF47YE4GDpTqQ3yUpFyXZpyUMI0cMumvj2VmE4MLz77jZ0vY_6Q63FUjWEo/exec' 
    try:
        # 1. 브라우저 get방식
        encoded_text = urllib.parse.quote(message)
        full_url = f"{GAS_URL}?message={encoded_text}"
        
        # 2. 일반 웹 브라우저에서 접속한 것처럼 User-Agent 헤더 추가
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        
        response = requests.get(full_url, headers=headers, timeout=15)
        
        # 3. 실제 GAS가 응답한 내용과 상태 코드 출력 (원인 파악용)
        #print("상태 코드:", response.status_code)
        #print("응답 내용:", response.text[:200])
        
    except requests.RequestException as error:
        print(f"GAS 전송 실패: {error}")

    """
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print(message)
        return

    chunks = []

    while len(message) > 4000:
        split_pos = message.rfind("\n", 0, MAX_MESSAGE_LENGTH)

        if split_pos == -1:
            split_pos = MAX_MESSAGE_LENGTH

        chunks.append(message[:split_pos])
        message = message[split_pos:].lstrip()

    if message:
        chunks.append(message)

    # 전송
    for chunk in chunks:
        try:
            response = requests.post(
                f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                json={
                    "chat_id": TELEGRAM_CHAT_ID,
                    "text": chunk,
                },
                timeout=60,
            )

            # Rate Limit
            if response.status_code == 429:
                retry_after = response.json().get(
                    "parameters", {}
                ).get("retry_after", 5)

                print(
                    f"Telegram 429 발생, {retry_after}초 후 재시도"
                )

                time.sleep(retry_after)

                requests.post(
                    f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage",
                    json={
                        "chat_id": TELEGRAM_CHAT_ID,
                        "text": chunk,
                    },
                    timeout=60,
                )

            elif response.status_code != 200:
                print(
                    f"Telegram 오류: {response.status_code}"
                )
                print(response.text)

        except Exception as e:
            print(f"Telegram 전송 실패: {e}")

        time.sleep(1)
    """


def get_products():

    page = 0
    products = {}

    while True:

        params = {
            "minPrice": 0,
            "maxPrice": 30000,
            "dataRanges[0].min": 31,
            #"saleMonthRanges[0].min": 24, # 24개월 이상만 추출됨, 평생이 누락, 다 출해서 걸러냄
            "page": page,
            "size": 100,
            "sortBy": "product.updatedAt",
            "sortDirection": "DESC",
        }

        content = None

        # 스케줄 실행 시 타임아웃 에러가 너무 자주 발생, 3회 시도
        for attempt in range(1):

            try:
                response = requests.get(
                    URL,
                    params=params,
                    headers={
                        "User-Agent": (
                            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/137.0.0.0 Safari/537.36"
                        ),
                        "Referer": "https://www.mvnohub.kr/product/products.do",
                    },
                    timeout=30,
                )

                response.raise_for_status()

                # JSON 변환도 재시도 구문 안에서 처리
                data = response.json()

                # 응답 구조 확인
                content = data["pageResult"]["content"]

                if not isinstance(content, list):
                    raise ValueError("요금제 목록이 리스트 형식이 아닙니다.")

                print(
                    f"MVNOHub 응답 정상 "
                    f"({attempt + 1}회 시도): "
                    f"{response.status_code}, "
                    f"요금제 {len(content)}개"
                )

                break

            except Exception as e:

                print(
                    f"MVNOHub {attempt + 1}회 시도 실패: "
                    f"{type(e).__name__}: {e}"
                )

                # 응답 내용 확인용 로그
                if 'response' in locals():
                    print(
                        "응답 형식:",
                        response.headers.get("Content-Type")
                    )
                    print(
                        "응답 내용:",
                        repr(response.text[:300])
                    )

                if attempt < 2:
                    print("60초 후 재시도합니다.")
                    time.sleep(60)

                else:
                    send_telegram(
                        f"MVNOHub 요청 및 데이터 처리 최종 실패\n"
                        f"{type(e).__name__}: {e}"
                    )

                    # 실패와 정상적인 빈 결과를 구분
                    return None

        # 정상적으로 받은 데이터가 없으면 중단
        if content is None:
            return None

        if not content:
            break


        for p in content:
            if str(p["contractDiscountPeriod"]) not in ("24", "0"): continue  # 24개월 평생요금(0월)만 추출
            product_id = str(p["productId"])
            products[product_id] = {
                "productId": p["productId"],
                "partnerName": p["partnerName"],
                "productName": p["productName"],
                "networkOperator": p["networkOperator"],
                "networkProtocol": p["networkProtocol"],
                "monthlyPaymentFee": p["monthlyPaymentFee"],
                "data": p["data"],
                "dataAfter": p["dataAfter"],
                "contractDiscountPeriod": p["contractDiscountPeriod"],
                "contractDiscountAmount": p["contractDiscountAmount"],
            }   

        if len(content) < 100: break  # 한페이지에 요금제 갯수가 100개 이하면 다음페이지 볼 필요 없으니 break

        page += 1

    return products


def load_state():

    if not os.path.exists(STATE_FILE):
        return {}

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_state(data):

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=2,
        )


def format_product(p):
    if str(p["contractDiscountPeriod"]) == "0":
        after_fee_text = " (평생)"
    else:
        after_fee = (p["monthlyPaymentFee"]+p["contractDiscountAmount"])
        after_fee_text = (f"\n할인기간 : {p['contractDiscountPeriod']}개월 후 {after_fee:,}원")

    if p["dataAfter"] == "0Mbps":
        after_data = ""
    else:
        after_data = (f"+{p['dataAfter']}")
        
    return (
        f"사업자 : {p['partnerName']}\n"
        f"상품명 : {p['productName']}\n"
        f"망 : {p['networkOperator']} {p['networkProtocol']}\n"
        f"데이터 : {p['data']}GB{after_data}\n"
        f"요금 : {p['monthlyPaymentFee']:,}원{after_fee_text}\n\n"
    )


def check_changes(previous, current):
    global tele_msg
    for product_id, product in current.items():

        # 신규 상품
        if product_id not in previous:
            #print("[알뜰폰허브] 🆕 신규 요금제 발견\n\n" + format_product(product))
            tele_msg += "[알뜰폰허브]\n\n🆕 신규 요금제 발견\n\n" + format_product(product)
            continue

        # 변경 여부
        if product != previous[product_id]:
            tele_msg += "[알뜰폰허브]\n\n🔄 요금제 변경\n\n" + format_product(product)


def main():
    global tele_msg
    #send_telegram("GitHub Actions 테스트\n\n알뜰폰 모니터링이 정상 동작합니다.")
    current = get_products()
    if current is None:
        print("알뜰폰허브 수집 실패 - 기존 데이터 유지")
        return
        
    print(f"현재 요금제 수: {len(current)}")
    previous = load_state()

    if previous:
        check_changes(previous, current)
        if tele_msg: 
            send_telegram(tele_msg) # 신규 및 변경 된 요금제 정보 모아서 한번만 전송
        else:
            send_telegram('[알뜰폰허브] 신규 및 변경 요금제 정보 없음') 
    else:
        print("최초 실행 - 상태파일 생성")

    save_state(current)


if __name__ == "__main__":
    main()
