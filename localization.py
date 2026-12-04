import re


SUPPORTED_LANGUAGES = {"ko", "en"}

STATIC_EN = {
    "서버 안에서만 사용할 수 있습니다.": "This command can only be used in a server.",
    "서버 사용자 선택 메뉴에서 사용자를 선택하세요.": "Select a server member from the user picker.",
    "송금 대상을 먼저 선택하세요.": "Choose a transfer recipient first.",
    "정수를 입력하세요.": "Enter a whole number.",
    "숫자를 입력하세요.": "Enter a number.",
    "1부터 2,147,483,647 사이의 정수를 입력하세요.": "Enter a whole number between 1 and 2,147,483,647.",
    "지정가는 1부터 2,147,483,647 사이여야 합니다.": "Limit price must be between 1 and 2,147,483,647.",
    "이 양식을 연 사용자만 제출할 수 있습니다.": "Only the user who opened this form can submit it.",
    "해당 사용자가 이 서버에 없습니다.": "That member is not in this server.",
    "작업을 완료하지 못했습니다. 다시 시도하거나 관리자에게 문의하세요.": "The action could not be completed. Please try again or contact an administrator.",
    "양식이 만료되었습니다. 명령어를 다시 실행하세요.": "This form has expired. Run the command again.",
    "이 양식을 시작한 사용자만 계속할 수 있습니다.": "Only the user who started this form can continue.",
    "이 사용자 선택 화면을 연 사용자만 사용할 수 있습니다.": "Only the user who opened this user picker can use it.",
    "이 메뉴를 연 사용자만 사용할 수 있습니다.": "Only the user who opened this menu can use it.",
    "먼저 기능을 선택하세요.": "Choose an action first.",
    "필요한 항목을 선택한 뒤 계속을 누르세요.": "Choose the required options, then continue.",
    "이 명령어는 서버 관리자만 사용할 수 있습니다.": "This command is available to server administrators only.",
    "이 작업은 서버 관리자만 사용할 수 있습니다.": "This action is available to server administrators only.",
    "이 메뉴는 서버 관리자만 사용할 수 있습니다.": "This menu is available to server administrators only.",
    "이 명령어를 사용할 권한이 없습니다.": "You do not have permission to use this command.",
    "관리자 권한이 확인되지 않아 실행하지 않았습니다.": "Administrator permissions could not be verified, so the action was not run.",
    "입력값 형식을 확인해 주세요. 채널은 목록에서 선택하거나 채널 이름을 입력해 주세요.": "Check the input format. Select a channel from the list or enter its name.",
    "요청을 처리하지 못했습니다.": "The request could not be processed.",
    "요청 처리 중 오류가 발생했습니다. 관리자에게 문의하세요.": "The command failed. Please contact a server administrator.",
    "작업을 완료하지 못했습니다. 관리자에게 문의하세요.": "The action could not be completed. Contact a server administrator.",
    "메뉴를 열지 못했습니다. 다시 시도하거나 관리자에게 문의하세요.": "Could not open the menu. Try again or contact a server administrator.",
    "데이터베이스 문제로 요청을 처리하지 못했습니다. 잠시 후 다시 시도해 주세요.": "The request could not be processed because of a database issue. Please try again later.",
    "Unsupported language.": "Unsupported language.",
    "상장 종목이 없습니다.": "There are no listed stocks.",
    "상장 폐지된 종목입니다.": "This stock has been delisted.",
    "해당 이름의 활성 주식을 찾을 수 없습니다.": "No active stock with that name was found.",
    "활성 재화가 없습니다.": "There are no active currencies.",
    "보유 중인 가상주식이 없습니다.": "You do not hold any virtual stocks.",
    "대출 내역이 없습니다.": "You have no loan history.",
    "캐릭터 레벨 신청 내역이 없습니다.": "You have no character level requests.",
    "처리 대기 중인 캐릭터 레벨 신청이 없습니다.": "There are no character level requests awaiting review.",
    "캐릭터 레벨 신청 대기 목록": "Pending character level requests",
    "거래 내역이 없습니다.": "You have no transaction history.",
    "등록된 계좌가 없습니다.": "No registered accounts were found.",
    "BP 잔액과 레벨을 확인합니다": "Check your BP balance and level",
    "오늘의 BP 출석 보상을 받습니다": "Claim today's BP attendance reward",
    "BP를 걸고 즉석복권을 합니다": "Play the instant lottery with BP",
    "흑백을 골라 BP를 겁니다": "Choose black or white and wager BP",
    "BP를 걸고 연속 도전 게임을 합니다": "Play the Go Stop game with BP",
    "BP를 벨로 환전합니다": "Convert BP into Bells",
    "BP 잔액과 레벨을 확인합니다.": "Check your BP balance and level.",
    "오늘은 이미 출석 보상을 받았습니다.": "You have already claimed today's attendance reward.",
    "보유 BP가 베팅 금액보다 적습니다.": "You do not have enough BP for that wager.",
    "오늘의 도박 횟수 15회를 모두 사용했습니다.": "You have used all 15 gambling plays for today.",
    "진행 중인 고스톱 도전을 먼저 마무리하세요.": "Finish your active Go Stop game first.",
    "이미 진행 중인 고스톱 도전이 있습니다.": "You already have an active Go Stop game.",
    "BP 환전은 1,000BP 단위로만 할 수 있습니다.": "BP can only be converted in multiples of 1,000.",
    "보유 BP가 환전 금액보다 적습니다.": "You do not have enough BP for this conversion.",
    "벨 재화를 찾을 수 없습니다.": "The Bell currency could not be found.",
    "복권 추첨값은 0~99 사이여야 합니다.": "Lottery draw must be between 0 and 99.",
    "흑백 선택 또는 추첨값이 올바르지 않습니다.": "The black/white pick or draw is invalid.",
    "이 고스톱 도전을 찾을 수 없습니다.": "This Go Stop game was not found.",
    "이 고스톱 도전은 이미 종료되었습니다.": "This Go Stop game has already ended.",
    "고스톱 처리 요청이 올바르지 않습니다.": "The Go Stop action is invalid.",
    "걸 BP": "BP to wager",
    "흑백 선택": "Pick black or white",
    "환전할 BP": "BP to convert",
    "보유 BP 내에서 걸 금액을 입력하세요": "Enter a wager up to your available BP",
    "흑 또는 백을 선택하세요": "Choose black or white",
    "1,000BP 단위로 입력하세요": "Enter an amount in multiples of 1,000 BP",
    "흑": "Black",
    "백": "White",
    "미체결 주문이 없습니다.": "You have no open orders.",
    "보관 중인 아이템이 없습니다.": "You have no items stored at the bank.",
    "심사 대기 대출이 없습니다.": "There are no loans awaiting review.",
    "진행 중인 은행 의뢰가 없습니다.": "There are no active bank requests.",
    "은행 의뢰 내역이 없습니다.": "You have no bank request history.",
    "등록된 시장 공지가 없습니다.": "There are no market announcements.",
    "점수 미등록 · 무작위 변동": "Unscored · random movement",
    "점수 미등록 종목에 하루 -10%~+10% 무작위 변동을 적용했습니다.": "A random daily price movement of -10% to +10% was applied to stocks without scores.",
    "저장하고 공지 채널에 게시했습니다.": "Saved and posted to the announcement channel.",
    "저장했습니다. 게시할 채널이 설정되지 않아 공지 채널에는 올라가지 않았습니다.": "Saved, but no announcement channel is configured.",
    "아직 공개된 평가가 없습니다.": "No evaluation has been published yet.",
    "아직 체결된 거래가 없습니다.": "No trades have been completed yet.",
    "기본재화는 사용 중지할 수 없습니다.": "The base currency cannot be disabled.",
    "잔액이나 진행 중인 대출이 남아 있어 사용 중지할 수 없습니다.": "This currency cannot be disabled while balances or active loans remain.",
    "미체결 주식 주문이 있어 기본재화를 변경할 수 없습니다. 주문을 먼저 취소하거나 시장 마감까지 기다려 주세요.": "The base currency cannot be changed while stock orders are open. Cancel them first or wait for the market close.",
    "주식 시세와 거래 기록이 있어 기본재화를 변경할 수 없습니다.": "The base currency cannot be changed because stock prices and trade records already exist.",
    "이미 상장된 종목입니다.": "This stock is already listed.",
    "총 발행 주식 수는 2,147,483,647주를 넘을 수 없습니다.": "Total issued shares cannot exceed 2,147,483,647.",
    "본인에게 송금할 수 없습니다.": "You cannot transfer funds to yourself.",
    "본인 계좌 상태는 변경할 수 없습니다.": "You cannot change your own account status.",
    "동결된 계좌와는 송금할 수 없습니다.": "Transfers to or from frozen accounts are not allowed.",
    "계좌가 동결되어 거래할 수 없습니다. 관리자에게 문의하세요.": "This account is frozen and cannot make transactions. Contact a server administrator.",
    "지갑 잔액이 부족합니다.": "Your wallet balance is insufficient.",
    "예금 잔액이 부족합니다.": "Your deposit balance is insufficient.",
    "서로 다른 재화를 선택하세요.": "Choose two different currencies.",
    "환전 결과가 1 미만입니다. 더 큰 금액을 입력하세요.": "The exchange result is less than 1. Enter a larger amount.",
    "이 계좌는 동결되어 거래할 수 없습니다. 관리자에게 문의하세요.": "This account is frozen. Contact a server administrator.",
    "계좌가 없습니다. `/profile`에서 계좌 기능을 선택하세요.": "You do not have an account. Open `/profile` and select the account action first.",
    "기준가는 참고값이며, 체결가는 주문 결과에 따라 달라집니다.": "Reference prices are estimates; final prices depend on matched orders.",
    "기준가와 시가총액은 참고값입니다. 체결가는 주문 결과에 따라 달라집니다.": "Reference prices and market cap are estimates. Final prices depend on matched orders.",
    "평가액은 기준가로 계산한 참고값입니다.": "Values are estimates based on the reference price.",
    "소개가 등록되지 않았습니다.": "No description is available.",
    "취소할 수 있는 본인 주문이 없습니다.": "You have no open order that can be canceled.",
    "상환 가능한 본인 대출을 찾을 수 없습니다.": "No repayable loan was found for your account.",
    "연장할 수 있는 본인 대출을 찾을 수 없습니다.": "No loan that can be extended was found for your account.",
    "관리자가 대출 연장 기간과 횟수를 아직 설정하지 않았습니다.": "An administrator has not configured loan extension settings yet.",
    "이 대출은 설정된 연장 횟수를 모두 사용했습니다.": "This loan has reached its extension limit.",
    "신용 대출은 골드 등급 이상부터 신청할 수 있습니다.": "Credit loans are available to Gold tier and above.",
    "신용 대출은 벨로만 신청할 수 있습니다.": "Credit loans can only be requested in Bell.",
    "담보 대출은 실버 등급 이상부터 신청할 수 있습니다.": "Collateral loans are available to Silver tier and above.",
    "담보 대출은 벨로만 신청할 수 있습니다.": "Collateral loans can only be requested in Bell.",
    "대출 기간 연장은 골드 등급 이상부터 사용할 수 있습니다.": "Loan extensions are available to Gold tier and above.",
    "VIP 등급 이상만 라운지를 이용할 수 있습니다.": "The lounge is available to VIP tier and above.",
    "VIP 라운지 채널이 아직 설정되지 않았습니다.": "The VIP lounge channel has not been configured yet.",
    "서버에서 [VIP] 등급 역할을 찾지 못했습니다.": "Could not find a [VIP] tier role in this server.",
    "구매 완료 처리에는 실제 구매 금액(벨)을 입력해야 합니다.": "Enter the actual purchase price in Bells to fulfill this request.",
    "대기 중인 대출 신청을 찾을 수 없습니다.": "No pending loan application was found.",
    "관리자가 게임에서 확인한 담보 가치를 입력해야 합니다.": "Enter the collateral value verified by an administrator in-game.",
    "신청 금액이 확인된 담보 가치보다 큽니다.": "The requested amount exceeds the verified collateral value.",
    "신용 대출 승인에는 담보 가치를 입력할 수 없습니다.": "Collateral value cannot be entered when approving a credit loan.",
    "신용 대출은 골드 등급 이상만 승인할 수 있습니다.": "Only Gold tier and above can receive an approved credit loan.",
    "현재 신용 대출 한도를 초과해 승인할 수 없습니다.": "This loan cannot be approved because it exceeds the current credit limit.",
    "반환 가능한 상환 완료 담보를 찾을 수 없습니다.": "No repaid collateral loan ready for return was found.",
    "해당 담보 대출을 찾을 수 없습니다.": "The collateral loan was not found.",
    "기한이 지난 보관 중인 담보를 찾을 수 없습니다.": "No held collateral past its due date was found.",
    "대출을 지급할 수 없습니다.": "The loan cannot be paid out.",
    "동결된 계좌에는 대출을 지급할 수 없습니다.": "A loan cannot be paid to a frozen account.",
    "대상 사용자의 지갑 잔액이 부족합니다.": "The target user's wallet balance is insufficient.",
    "이 등급의 보관 한도가 설정되지 않았습니다.": "A storage limit has not been configured for this tier.",
    "은행 보관 수량이 부족합니다.": "The stored item quantity is insufficient.",
    "은행 의뢰는 플래티넘 등급 이상부터 이용할 수 있습니다.": "Bank requests are available to Platinum tier and above.",
    "진행 중인 은행 의뢰는 사용자당 최대 5건까지 가능합니다.": "Each user can have up to 5 active bank requests.",
    "은행 의뢰를 찾을 수 없습니다.": "The bank request was not found.",
    "현재 상태에서 해당 의뢰 상태로 변경할 수 없습니다.": "This request cannot be moved to that status.",
    "텍스트 채널을 찾지 못했습니다. 자동완성 목록에서 선택하거나 채널 이름을 확인해 주세요.": "Text channel not found. Select one from autocomplete or check the channel name.",
    "해당 길드의 지정 관계자는 자기 종목 평가에 참여할 수 없습니다.": "A designated stock officer cannot evaluate their own stock.",
    "봇 계정은 레벨을 신청할 수 없습니다.": "Bot accounts cannot request a level.",
    "레벨 신청 근거는 1,000자 이내로 입력하세요.": "Level request evidence must be 1,000 characters or fewer.",
    "이미 처리 대기 중인 캐릭터 레벨 신청이 있습니다.": "You already have a character level request awaiting review.",
    "이 사용자에게 처리 대기 중인 캐릭터 레벨 신청이 없습니다.": "This member has no character level request awaiting review.",
    "거절 사유는 1~500자로 입력하세요.": "The rejection reason must be 1–500 characters.",
    "처리 대기 중인 신청 번호를 찾을 수 없습니다.": "No pending request with that ID was found.",
    "오늘 공지할 미게시 평가가 없습니다.": "There are no unpublished evaluations to announce today.",
    "같은 이름의 종목이 이미 있습니다.": "A stock with that name already exists.",
    "아이템 이름을 입력하세요.": "Enter an item name.",
    "아이템·재료 이름을 입력하세요.": "Enter an item or material name.",
    "담보 아이템 이름을 입력하세요.": "Enter the name of the collateral item.",
    "20:30~21:00 시세 산정 시간에는 주문할 수 없습니다.": "Orders are unavailable during the 20:30–21:00 market pricing window (KST).",
    "평가는 한국 시간 20:30~21:00 사이에만 등록할 수 있습니다.": "Evaluations can only be submitted between 20:30 and 21:00 KST.",
    "서버에서만 공지 채널을 설정할 수 있습니다.": "Announcement channels can only be configured in a server.",
    "주문 금액이 너무 큽니다.": "The order amount is too large.",
    "주문 금액을 지갑에서 확보할 수 없습니다.": "The order amount could not be reserved from your wallet.",
    "매도 가능한 보유 주식 수가 부족합니다.": "You do not hold enough shares to place this sell order.",
    "미체결 매도 주문을 제외한 보유 주식이 부족합니다.": "You do not have enough shares after excluding open sell orders.",
    "신용 대출 한도를 초과합니다.": "This exceeds the credit loan limit.",
    "신용 대출 신청이 한도를 초과합니다.": "This credit loan application exceeds the limit.",
    "담보 가치가 부족합니다.": "The collateral value is insufficient.",
    "대출 연장 기간과 횟수가 아직 설정되지 않았습니다.": "Loan extension settings have not been configured yet.",
    "처리하지 못했습니다.": "The action could not be completed.",
    "종목별 관계자는 최대 2명까지 지정할 수 있습니다.": "Each stock can have up to 2 designated officers.",
    "해당 종목의 관계자 지정을 찾을 수 없습니다.": "No officer assignment was found for that stock.",
    "평가 점수가 허용 범위를 벗어났습니다.": "The evaluation score is outside the allowed range.",
    "이 확인 버튼은 요청한 관리자만 사용할 수 있습니다.": "Only the administrator who started this action can use these buttons.",
    "이 메뉴는 명령을 실행한 사용자만 사용할 수 있습니다.": "Only the user who opened this menu can use it.",
    "잔액이 없습니다.": "No balances were found.",
    "작업을 취소했습니다.": "Action canceled.",
    "처리하지 못했습니다:": "Could not complete the action:",
    "확인": "Confirm",
    "취소": "Cancel",
    "도움말": "Help",
    "메뉴": "Menu",
    "주식 목록": "Stock list",
    "언어 전환": "Switch language",
    "아래에서 일반 이용자 명령과 관리자 전용 명령을 구분했습니다.": "Commands are grouped into user and administrator sections below.",
    "일반 이용자 명령어": "User commands",
    "관리자 전용 명령어": "Administrator commands",
    "계속": "continued",
    "관리자 전용": "Administrator only",
    "ROBELLANK 은행 봇 도움말": "ROBELLANK Bank Bot Help",
    "ROBELLANK 은행 봇": "ROBELLANK Bank Bot",
    "내 가상주식 포트폴리오": "My Virtual Stock Portfolio",
    "기준가": "Reference price",
    "발행·유통 규모": "Issued and circulating shares",
    "주문 호가": "Order book",
    "호가": "Order book",
    "최근 평가": "Latest evaluation",
    "평가 근거": "Evaluation evidence",
    "최근 체결": "Recent trades",
    "평가 전": "Not evaluated",
    "변동": "Change",
    "미평가": "Not evaluated",
    "기본": "Base",
    "무작위": "Random",
    "콘텐츠": "Content",
    "활동": "Activity",
    "인원": "Members",
    "사건": "Events",
    "성장": "Growth",
    "영향력": "Influence",
    "여론": "Sentiment",
    "가격": "Price",
    "점": " pts",
    "일간 변동": "Daily change",
    "유통량": "Circulating shares",
    "시가총액": "Market cap",
    "최고 매수": "Best bid",
    "최저 매도": "Best ask",
    "없음": "None",
    "대기 중": "Open",
    "일부 체결": "Partially filled",
    "담보": "Collateral",
    "신용": "Credit",
    "원금": "Principal",
    "남은 원리금": "Remaining balance",
    "만기": "Due",
    "확인 가치": "Verified value",
    "지갑": "Wallet",
    "예금": "Deposit",
    "수락": "Accepted",
    "거절": "Declined",
    "완료": "Completed",
    "pending": "Pending",
    "accepted": "Accepted",
    "declined": "Declined",
    "fulfilled": "Fulfilled",
    "repaid": "Repaid",
    "approved": "Approved",
    "defaulted": "Defaulted",
    "rejected": "Rejected",
    "partial": "Partially filled",
    "open": "Open",
    "cancelled": "Canceled",
    "fulfilled": "Fulfilled",
    "pending": "Pending",
    "partial": "Partially filled",
    "open": "Open",
    "은행 계좌를 개설합니다": "Open a bank account",
    "예금과 지갑 사이에서 재화를 이동합니다": "Move funds between your wallet and deposit",
    "지갑·예금 잔액을 확인합니다": "Check wallet and deposit balances",
    "다른 사용자에게 재화를 송금합니다": "Transfer currency to another user",
    "지갑에서 예금으로 옮깁니다": "Move funds from wallet to deposit",
    "예금에서 지갑으로 옮깁니다": "Move funds from deposit to wallet",
    "재화를 기본 환율로 환전합니다": "Exchange currency at the base rate",
    "재화별 잔액 순위를 확인합니다": "View the balance leaderboard by currency",
    "내 등급, 신용점수, 은행 혜택을 확인합니다": "View your tier, credit score, and bank benefits",
    "상장 종목 목록": "List listed stocks",
    "상장된 모든 종목을 표로 확인합니다": "View all listed stocks in a table",
    "종목 소개·시세·호가·평가를 확인합니다": "View stock details, prices, orders, and evaluation",
    "지정가로 주식을 매수합니다": "Buy shares at a limit price",
    "보유 주식을 지정가로 매도합니다": "Sell shares at a limit price",
    "내 미체결 주문을 확인합니다": "View your open orders",
    "본인 미체결 주문을 취소합니다": "Cancel one of your open orders",
    "보유 주식과 평가액을 확인합니다": "View your shares and estimated value",
    "은행 봇 사용법과 전체 명령어를 확인합니다": "View bank bot help and all commands",
    "주요 명령어를 안내합니다": "Show commonly used commands",
    "봇 응답 언어를 한국어 또는 English로 설정합니다": "Set the bot response language to Korean or English",
    "골드 이상: 벨 신용 대출을 신청합니다": "Gold tier and above: apply for a Bell credit loan",
    "실버 이상: 게임에서 확인받을 담보 대출을 신청합니다": "Silver tier and above: apply for an in-game collateral loan",
    "내 대출 목록": "List your loans",
    "대출을 상환합니다": "Repay a loan",
    "골드 이상: 대출 기간을 연장합니다": "Gold tier and above: extend a loan term",
    "관리자: 심사 대기 대출 목록": "Administrator: list pending loan applications",
    "대출 신청을 승인합니다": "Approve a loan application",
    "담보 반환 또는 연체 담보 회수를 기록합니다": "Record returned or seized collateral",
    "대출 신청을 거절합니다": "Decline a loan application",
    "상환 완료된 담보의 게임 내 반환을 기록합니다": "Record the in-game return of repaid collateral",
    "관리자 재량으로 신용점수를 직접 설정합니다": "Set a user's credit score at administrator discretion",
    "규정에 따른 신용점수 증감 사유를 선택합니다": "Adjust credit score using a policy reason",
    "활성 재화·환율·일일 이자율을 확인합니다": "View active currencies, exchange rates, and daily interest",
    "관리자: 재화를 생성하거나 설정을 갱신합니다": "Administrator: create a currency or update its settings",
    "관리자: 기본재화를 지정합니다": "Administrator: set the base currency",
    "관리자: 기본재화 기준 환전가치를 변경합니다": "Administrator: change the exchange value against the base currency",
    "관리자: 일일 예금·대출 이자율을 변경합니다": "Administrator: change daily deposit and loan interest rates",
    "관리자: 재화를 비활성화합니다": "Administrator: disable a currency",
    "관리자: 게임 내 인증을 마친 재화를 지급합니다": "Administrator: grant currency verified in-game",
    "관리자: 재화를 회수합니다": "Administrator: remove currency",
    "관리자: 계좌를 동결합니다": "Administrator: freeze an account",
    "관리자: 계좌 동결을 해제합니다": "Administrator: unfreeze an account",
    "관리자: 전체 계좌의 지갑·예금 통화량을 확인합니다": "Administrator: view total wallet and deposit supply",
    "플래티넘 이상 신용대출 추가 한도(벨)를 설정합니다": "Set the additional Bell credit limit for Platinum tier and above",
    "VIP 예금 추가 일일 이자율을 설정합니다": "Set the VIP additional daily deposit interest rate",
    "등급별 은행 아이템 보관 한도를 설정합니다": "Set the bank item storage limit for each tier",
    "신규 대출 기본 기간을 설정합니다(일, 0=기간 없음)": "Set the default term for new loans (days; 0 means no term)",
    "대출 연장 일수와 횟수를 설정합니다": "Set the number of days and limit for loan extensions",
    "내 은행 보관 아이템을 확인합니다": "View items stored at the bank",
    "관리자: 게임에서 확인한 아이템을 은행에 보관합니다": "Administrator: record items verified in-game as stored at the bank",
    "관리자: 게임에서 반환한 아이템을 기록에서 제거합니다": "Administrator: remove items returned in-game from the records",
    "아이템·재료를 은행에 찾아달라고 요청합니다": "Request that the bank find an item or material",
    "내 은행 의뢰 현황을 확인합니다": "View your bank request status",
    "관리자: 진행 중인 은행 의뢰를 확인합니다": "Administrator: view active bank requests",
    "관리자: 의뢰를 수락·거절·완료 처리합니다": "Administrator: accept, decline, or complete a request",
    "관리자가 확인한 캐릭터·리더보드 레벨을 등록합니다": "Record character and leaderboard levels verified by an administrator",
    "VIP 전용 라운지 채널을 설정합니다": "Set the VIP-only lounge channel",
    "동맹 길드장: 골드 역할을 받을 사용자 2명을 지정합니다": "Guild leader: designate two members for Gold roles; server administrators assign the roles",
    "VIP 전용 라운지 채널을 엽니다": "Open the VIP-only lounge channel",
    "레벨을 등록할 사용자": "Select a member whose levels will be recorded",
    "확인한 게임 캐릭터 레벨": "Verified character level",
    "확인한 리더보드 봇 레벨": "Verified leaderboard bot level",
    "VIP 전용으로 지정할 채널": "Select the channel for VIP access",
    "첫 번째 승급 대상": "First member to promote",
    "두 번째 승급 대상": "Second member to promote",
    "구매 완료 처리에는 실제 구매 금액(벨)을 입력해야 합니다.": "Enter the actual purchase price in Bells to fulfill this request.",
    "구매 금액은 0 이상이어야 합니다.": "Purchase cost must be zero or greater.",
    "의뢰인의 벨 지갑 잔액이 부족합니다. 필요": "The requester does not have enough Bells. Required",
    "최근 시장 공지를 확인합니다": "View recent market announcements",
    "관리자: 가상 시장 찌라시를 공지합니다": "Administrator: post an unverified market rumor",
    "길드 주식을 상장합니다": "List a guild stock",
    "종목 소개를 등록하거나 수정합니다": "Create or update a stock description",
    "주식을 신규 발행하여 보유자에게 지급합니다": "Issue new shares to a holder",
    "보유 주식을 소각합니다": "Burn shares held by a user",
    "상장을 폐지하고 미체결 주문을 취소합니다": "Delist a stock and cancel its open orders",
    "종목의 세부 평가 점수와 근거를 등록합니다": "Submit a detailed stock score and supporting evidence",
    "오늘 평가와 새 주가를 공지합니다": "Announce today's evaluations and new prices",
    "관리자 전용 · 시세·뉴스 공지 채널을 설정합니다": "Administrator only · set the market and news announcement channel",
    "확인된 시장 소식을 등록합니다": "Post verified market news",
    "길드 관계자를 지정합니다 (종목별 최대 2명)": "Assign a guild officer (up to 2 per stock)",
    "길드 관계자 지정을 해제합니다": "Remove a guild officer assignment",
    "내 최근 은행·주식 거래내역을 확인합니다": "View your recent bank and stock transactions",
}

LABEL_EN = (
    ("평가일", "Evaluation date"),
    ("현재 기준가", "Current reference price"),
    ("전체 주식 시세표", "All stock prices"),
    ("길드 가상주식", "Guild stocks"),
    ("신규 상장", "New listing"),
    ("종목 소개 수정", "Stock description updated"),
    ("초기 발행", "Initial issue"),
    ("종목 이름", "Stock name"),
    ("발행·유통 규모", "Issued and circulating shares"),
    ("유통량", "Circulating shares"),
    ("시가총액", "Market cap"),
    ("기본재화", "base currency"),
    ("기준가", "Reference price"),
    ("일간 변동", "Daily change"),
    ("현재 평가액", "Current value"),
    ("즉시 체결", "Filled immediately"),
    ("미체결", "Remaining"),
    ("지정가", "Limit price"),
    ("최근 체결", "Recent trades"),
    ("최근 세부 평가", "Latest evaluation"),
    ("최근 평가", "Latest evaluation"),
    ("평가 근거", "Evaluation evidence"),
    ("주문 호가", "Order book"),
    ("호가", "Order book"),
    ("최고 매수", "Best bid"),
    ("최저 매도", "Best ask"),
    ("변동", "Change"),
    ("원금", "Principal"),
    ("남은 원리금", "Remaining balance"),
    ("확인 가치", "Verified value"),
    ("시가", "Market price"),
    ("등급", "Tier"),
    ("신용점수", "Credit score"),
    ("신용대출 한도", "Credit limit"),
    ("남은 한도", "Remaining limit"),
    ("예금 이자", "Deposit interest"),
    ("대출 이자", "Loan interest"),
    ("보유 종목", "Holdings"),
    ("보유 현황", "Holdings"),
    ("지갑", "wallet"),
    ("예금", "deposit"),
)


PATTERNS = [
    (
        re.compile(
            r"^캐릭터 레벨 신청 #(?P<id>\d+)을 접수했습니다\. 신청 레벨 "
            r"(?P<level>[\d,]+)\. 관리자가 확인 후 지정합니다\.$",
            re.S,
        ),
        lambda m: f"Character level request #{m['id']} submitted for level {m['level']}. An administrator will verify and assign it.",
    ),
    (
        re.compile(
            r"^캐릭터 레벨 신청 #(?P<id>\d+) · 신청 레벨 (?P<requested>[\d,]+) · "
            r"상태 (?P<status>대기 중|승인|거절)"
            r"(?: · 지정 레벨 (?P<assigned>[\d,]+))?"
            r"(?: · 메모: (?P<note>.*))?$",
            re.S,
        ),
        lambda m: f"Character level request #{m['id']} · requested {m['requested']} · "
        f"{'pending' if m['status'] == '대기 중' else 'approved' if m['status'] == '승인' else 'declined'}"
        + (f" · assigned {m['assigned']}" if m["assigned"] else "")
        + (f" · note: {m['note']}" if m["note"] else ""),
    ),
    (
        re.compile(
            r"^캐릭터 레벨 신청 #(?P<id>\d+) 승인 완료 · <@(?P<user>\d+)> "
            r"신청 (?P<requested>[\d,]+) → 확인 (?P<confirmed>[\d,]+) · "
            r"리더보드 (?P<leaderboard>[\d,]+)\. 현재 등급 (?P<tier>.+) · "
            r"기본 은행 명령 (?P<commands>\d+)/5 · 완료 거래 "
            r"(?P<transactions>[\d,]+)/10 · 벨 예금 (?P<savings>[\d,]+)/200,000\.$",
            re.S,
        ),
        lambda m: f"Approved character level request #{m['id']} for <@{m['user']}> · "
        f"requested {m['requested']} → verified {m['confirmed']} · "
        f"leaderboard {m['leaderboard']}. Current tier {m['tier']} · "
        f"basic bank commands {m['commands']}/5 · completed transactions "
        f"{m['transactions']}/10 · Bell savings {m['savings']}/200,000.",
    ),
    (
        re.compile(
            r"^캐릭터 레벨 신청 #(?P<id>\d+)을 거절했습니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Declined character level request #{m['id']}. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^\*\*(?P<stock>.+)\*\* · (?P<side>매수|매도) 주문 #(?P<id>\d+)\n"
            r"(?P<shares>[\d,]+)주 · 지정가 (?P<price>[\d,]+) · "
            r"체결 (?P<filled>[\d,]+)주 · 대기 (?P<remaining>[\d,]+)주$",
            re.S,
        ),
        lambda m: f"**{m['stock']}** · {'Buy' if m['side'] == '매수' else 'Sell'} order #{m['id']}\n"
        f"{m['shares']} shares · limit {m['price']} · filled {m['filled']} · open {m['remaining']}",
    ),
    (
        re.compile(
            r"^(?P<date>\d{4}-\d{2}-\d{2}) · 미평가 · 무작위 변동 "
            r"(?P<change>[+-]?\d+)%\n(?P<old>[\d,]+) → (?P<new>[\d,]+)$",
            re.S,
        ),
        lambda m: f"{m['date']} · Not evaluated · random change {m['change']}%\n"
        f"{m['old']} → {m['new']}",
    ),
    (
        re.compile(
            r"^(?P<date>\d{4}-\d{2}-\d{2}) · 기본 (?P<base>[+-]?\d+)점 \+ "
            r"무작위 (?P<random>[+-]?\d+)점 = \*\*(?P<final>[+-]?\d+)점\*\*\n"
            r"콘텐츠 (?P<content>[+-]?\d+)/6 · 활동 (?P<activity>[+-]?\d+)/6 · "
            r"인원 (?P<members>[+-]?\d+)/5\n사건 (?P<events>[+-]?\d+)/8 · "
            r"성장 (?P<growth>[+-]?\d+)/5 · 영향력 (?P<influence>[+-]?\d+)/5 · "
            r"여론 (?P<sentiment>[+-]?\d+)/5\n가격 (?P<old>[\d,]+) → "
            r"(?P<new>[\d,]+) \((?P<change>[+-]?\d+)%\)$",
            re.S,
        ),
        lambda m: (
            f"{m['date']} · Base {m['base']} pts + random {m['random']} pts = "
            f"**{m['final']} pts**\n"
            f"Content {m['content']}/6 · Activity {m['activity']}/6 · "
            f"Members {m['members']}/5\n"
            f"Events {m['events']}/8 · Growth {m['growth']}/5 · "
            f"Influence {m['influence']}/5 · Sentiment {m['sentiment']}/5\n"
            f"Price {m['old']} → {m['new']} ({m['change']}%)"
        ),
    ),
    (
        re.compile(
            r"^(?P<amount>[\d,]+) (?P<currency>.+)을 예금했습니다\. 이자는 매일 한국 시간 자정에 반영됩니다\.$",
            re.S,
        ),
        lambda m: f"Deposited {m['amount']} {m['currency']}. Interest is applied daily at midnight KST.",
    ),
    (
        re.compile(
            r"^(?P<amount>[\d,]+) (?P<currency>.+)을 예금에서 지갑으로 옮겼습니다\.$",
            re.S,
        ),
        lambda m: f"Moved {m['amount']} {m['currency']} from deposit to wallet.",
    ),
    (
        re.compile(
            r"^등급: \*\*(?P<tier>.+?)\*\* · 신용점수 (?P<score>\d+)/100\n조건 충족 등급: (?P<eligible>.+?) \(역할은 운영진이 직접 지정\)\n혜택: (?P<benefits>.+)\n관리자 확인 레벨: 캐릭터 (?P<character_level>[\d,]+) · 리더보드 (?P<leaderboard_level>[\d,]+)\n은행 이용: 기본 명령 (?P<commands>\d+)/5 · 완료 거래 (?P<transactions>[\d,]+)/10 · 벨 예금 (?P<savings>[\d,]+)/200,000\n신용대출 한도 (?P<limit>[\d,]+)벨 · 사용 (?P<used>[\d,]+)벨 · 남은 한도 (?P<available>[\d,]+)벨\n아이템 보관함 (?P<stored>[\d,]+)/(?P<capacity>[\d,]+)개 · 신규 대출 기본 기간 (?P<term>[\d,]+)일 · 연장 (?P<extension_days>[\d,]+)일/(?P<extension_count>[\d,]+)회(?P<vip>\nVIP 예금 추가 이율: \+(?P<vip_rate>.+)%p)?(?P<leader>\n길드장 인원 조건으로 은행 내 플래티넘 혜택이 적용 중입니다\. Discord 역할은 봇이 변경하지 않습니다\.)?\n캐릭터 레벨은 유저 신청 후 관리자가 확인해 지정하고, 리더보드 레벨도 관리자가 입력합니다\. 등급 역할은 조건 충족과 별도로 운영진이 직접 부여합니다\.$",
            re.S,
        ),
        lambda m: _translate_tier(m),
    ),
    (
        re.compile(
            r"^\*\*(?P<stock>.+) 평가 저장\*\*\n기본 (?P<base>-?\d+)점 \+ 무작위 (?P<random>[+-]?\d+)점 = 최종 (?P<final>-?\d+)점 · 변동률 (?P<change>[+-]?\d+)% · 기준가 (?P<old>[\d,]+) → (?P<new>[\d,]+)\n21:00 시세 공지 예정\. 평가 #(?P<id>\d+)\.$",
            re.S,
        ),
        lambda m: f"**{m['stock']} evaluation saved**\nBase {m['base']} + random {m['random']} = final {m['final']} · change {m['change']}% · reference price {m['old']} → {m['new']}\nMarket update scheduled for 21:00 KST. Evaluation #{m['id']}.",
    ),
    (
        re.compile(
            r"^기준가 (?P<old>[\d,]+) → (?P<new>[\d,]+) \((?P<change>[+-]?\d+)%\)\n점수 미등록 종목에 하루 -10%~\+10% 무작위 변동을 적용했습니다\.$",
            re.S,
        ),
        lambda m: f"Reference price {m['old']} → {m['new']} ({m['change']}%)\nA random daily price movement of -10% to +10% was applied to stocks without scores.",
    ),
    (
        re.compile(
            r"^오늘 가상주식 시세 발표\n(?P<rows>.*)$", re.S
        ),
        lambda m: "Today's virtual stock prices\n" + _translate_market_report(m["rows"]),
    ),
    (
        re.compile(r"^재화 '(?P<name>.+)'을\(를\) 찾을 수 없습니다\.$", re.S),
        lambda m: f"Currency '{m['name']}' was not found.",
    ),
    (
        re.compile(
            r"^종목 이름 '(?P<name>.+)'을\(를\) 찾을 수 없습니다\.$", re.S
        ),
        lambda m: f"Stock '{m['name']}' was not found.",
    ),
    (
        re.compile(
            r"^신용 대출 한도를 초과합니다\. 현재 한도 (?P<limit>[\d,]+)벨, 사용 중 (?P<used>[\d,]+)벨입니다\.$",
            re.S,
        ),
        lambda m: f"This exceeds your credit loan limit. Limit: {m['limit']} Bell; used: {m['used']} Bell.",
    ),
    (
        re.compile(
            r"^보관 한도를 초과합니다\. 현재 (?P<current>[\d,]+)개 / 한도 (?P<capacity>[\d,]+)개\.$",
            re.S,
        ),
        lambda m: f"This exceeds your storage limit. Current: {m['current']} / {m['capacity']} items.",
    ),
    (
        re.compile(r"^찌라시 제목은 (?P<range>.+)자로 입력하세요\.$", re.S),
        lambda m: f"Rumor titles must be {m['range']} characters long.",
    ),
    (
        re.compile(r"^찌라시 내용은 (?P<range>.+)자로 입력하세요\.$", re.S),
        lambda m: f"Rumor content must be {m['range']} characters long.",
    ),
    (
        re.compile(r"^종목 이름은 (?P<range>.+)자여야 합니다\.$", re.S),
        lambda m: f"Stock names must be {m['range']} characters long.",
    ),
    (
        re.compile(r"^종목 소개는 (?P<range>.+)자로 입력하세요\.$", re.S),
        lambda m: f"Stock descriptions must be {m['range']} characters long.",
    ),
    (
        re.compile(
            r"^계좌가 동결되어 거래할 수 없습니다\. 관리자에게 문의하세요\.$",
            re.S,
        ),
        lambda m: "This account is frozen and cannot make transactions. Contact a server administrator.",
    ),
    (
        re.compile(
            r"^계좌가 준비되었습니다\. 기본재화는 (?P<currency>.+)입니다\. 지갑 잔액은 0, 신용점수는 50점으로 시작합니다\. 게임 내 재화를 관리자가 인증한 뒤 지급합니다\.$",
            re.S,
        ),
        lambda m: f"Your account is ready. The base currency is {m['currency']}. Your wallet starts at 0 and your credit score at 50. An administrator must verify in-game currency before issuing it.",
    ),
    (
        re.compile(r"^<@(?P<user>\d+)> 잔액\n(?P<rows>.*)$", re.S),
        lambda m: f"Balance for <@{m['user']}>\n{_translate_rows(m['rows'])}",
    ),
    (
        re.compile(
            r"^(?P<amount>[\d,]+) (?P<currency>.+) 송금했습니다\.$", re.S
        ),
        lambda m: f"Transferred {m['amount']} {m['currency']}.",
    ),
    (
        re.compile(
            r"^<@(?P<user>\d+)>에게 (?P<amount>[\d,]+) (?P<currency>.+) 송금했습니다\.$",
            re.S,
        ),
        lambda m: f"Transferred {m['amount']} {m['currency']} to <@{m['user']}>.",
    ),
    (
        re.compile(
            r"^(?P<amount>[\d,]+) (?P<from>.+) → (?P<received>[\d,]+) (?P<to>.+) 환전했습니다\. 소수점 이하 결과는 버림 처리됩니다\.$",
            re.S,
        ),
        lambda m: f"Exchanged {m['amount']} {m['from']} → {m['received']} {m['to']}. Fractional results are rounded down.",
    ),
    (
        re.compile(r"^\*\*(?P<currency>.+) 부자 순위\*\*\n(?P<rows>.*)$", re.S),
        lambda m: f"**{m['currency']} Leaderboard**\n{_translate_rows(m['rows'])}",
    ),
    (
        re.compile(
            r"^\*\*(?P<stock>.+)\*\* 주문 #(?P<id>\d+) · (?P<side>매수|매도) (?P<shares>[\d,]+)주\n지정가 (?P<price>[\d,]+) · 즉시 체결 (?P<filled>[\d,]+)주 · 미체결 (?P<remaining>[\d,]+)주\.$",
            re.S,
        ),
        lambda m: f"**{m['stock']}** order #{m['id']} · {'Buy' if m['side'] == '매수' else 'Sell'} {m['shares']} shares\nLimit price {m['price']} · Filled immediately {m['filled']} shares · Remaining {m['remaining']} shares.",
    ),
    (
        re.compile(
            r"^주문 #(?P<id>\d+)을 취소했습니다\.(?: 확보해 둔 (?P<refund>[\d,]+)을 지갑으로 돌려드렸습니다\.)?$",
            re.S,
        ),
        lambda m: f"Order #{m['id']} canceled."
        + (f" Refunded {m['refund']} to your wallet." if m['refund'] else ""),
    ),
    (
        re.compile(
            r"^신용 대출 신청 #(?P<id>\d+)을 접수했습니다\. 한도 (?P<limit>[\d,]+)벨 중 신청 후 남은 한도 (?P<available>[\d,]+)벨입니다\. 관리자 승인을 기다려 주세요\.$",
            re.S,
        ),
        lambda m: f"Credit loan application #{m['id']} submitted. Remaining limit after this request: {m['available']} Bell out of {m['limit']}. Waiting for administrator approval.",
    ),
    (
        re.compile(
            r"^담보 대출 신청 #(?P<id>\d+)을 접수했습니다: (?P<item>.+) (?P<quantity>[\d,]+)개 · (?P<amount>[\d,]+)벨\. 관리자가 게임 내 담보와 가치를 확인한 뒤 승인합니다\.$",
            re.S,
        ),
        lambda m: f"Collateral loan application #{m['id']} submitted: {m['quantity']} × {m['item']} · {m['amount']} Bell. An administrator will verify the in-game collateral and value before approval.",
    ),
    (
        re.compile(r"^(?P<amount>[\d,]+) 상환했습니다\. 남은 원리금: (?P<remaining>[\d,]+)\.(?: 신용점수 \+(?P<score>\d+)점 반영했습니다\.)?$", re.S),
        lambda m: f"Repaid {m['amount']}. Remaining loan balance: {m['remaining']}."
        + (f" Credit score increased by {m['score']} points." if m["score"] else ""),
    ),
    (
        re.compile(
            r"^대출 #(?P<id>\d+) 만기를 (?P<days>\d+)일 연장했습니다\. 새 만기: (?P<date>.+)$",
            re.S,
        ),
        lambda m: f"Extended loan #{m['id']} by {m['days']} days. New due date: {m['date']}",
    ),
    (
        re.compile(r"^대출 #(?P<id>\d+)을 승인하고 지급했습니다\.(?: 확인 담보 가치 (?P<value>[\d,]+)벨\.)?$", re.S),
        lambda m: f"Loan #{m['id']} approved and paid."
        + (f" Verified collateral value: {m['value']} Bell." if m["value"] else ""),
    ),
    (
        re.compile(
            r"^대출 #(?P<id>\d+) 신청을 거절했습니다\.$", re.S
        ),
        lambda m: f"Loan application #{m['id']} declined.",
    ),
    (
        re.compile(
            r"^대출 #(?P<id>\d+) 담보 (?P<action>반환|회수)을 기록했습니다: (?P<item>.+) (?P<quantity>[\d,]+)개 · <@(?P<user>\d+)>(?P<score> · 신용점수 -5점)?$",
            re.S,
        ),
        lambda m: (
            f"Recorded collateral {('return' if m['action'] == '반환' else 'seizure')} for loan #{m['id']}: "
            f"{m['quantity']} × {m['item']} from <@{m['user']}>."
            + (" Credit score decreased by 5 points." if m["score"] else "")
        ),
    ),
    (
        re.compile(
            r"^시세·뉴스 공지 채널을 (?P<channel>.+)로 설정했습니다\.$", re.S
        ),
        lambda m: f"Market and news announcements will be posted in {m['channel']}.",
    ),
    (
        re.compile(r"^시장을 공지했습니다\.$", re.S),
        lambda m: "The market announcement has been posted.",
    ),
    (
        re.compile(
            r"^재화 `(?P<name>.+)`를 사용 중지했습니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Disabled currency {m['name']}. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^재화 `(?P<currency>.+)`를 사용 중지합니다\. 잔액과 거래 기록은 보존됩니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Disable currency {m['currency']}? Balances and transaction history will be preserved. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^다음 종목을 다시 상장합니다: `(?P<stock>.+)`\. 기존 보유 주식과 거래 기록은 보존됩니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Relist {m['stock']}? Existing holdings and trade history will be preserved. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^다음 종목을 다시 상장했습니다: `(?P<stock>.+)`\. 기존 보유 주식과 거래 기록은 보존됩니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Relisted {m['stock']}. Existing holdings and trade history were preserved. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^재화 (?P<name>.+) \((?P<symbol>.+)\) 설정을 저장했습니다\. 환전가치 (?P<value>.+) · 예금 이자 (?P<deposit>.+)% · 대출 이자 (?P<loan>.+)%\.$",
            re.S,
        ),
        lambda m: f"Saved settings for {m['name']} ({m['symbol']}). Exchange value: {m['value']} · deposit interest: {m['deposit']}% · loan interest: {m['loan']}%.",
    ),
    (
        re.compile(
            r"^현재 기본재화는 `(?P<name>.+)`입니다\.$", re.S
        ),
        lambda m: f"The current base currency is {m['name']}.",
    ),
    (
        re.compile(
            r"^기본재화를 `(?P<name>.+)`로 지정했습니다\.$", re.S
        ),
        lambda m: f"Set {m['name']} as the base currency.",
    ),
    (
        re.compile(
            r"^(?P<name>.+) 환전가치를 (?P<value>.+)로 변경했습니다\.$",
            re.S,
        ),
        lambda m: f"Changed the exchange value of {m['name']} to {m['value']}.",
    ),
    (
        re.compile(
            r"^(?P<name>.+) 일일 예금 이자 (?P<deposit>.+)% · 대출 이자 (?P<loan>.+)%로 변경했습니다\.$",
            re.S,
        ),
        lambda m: f"Updated {m['name']} daily rates: deposit {m['deposit']}% · loan {m['loan']}%.",
    ),
    (
        re.compile(
            r"^<@(?P<user>\d+)> 신용점수? ?(?P<old>\d+)점(?:에서|에서 ) (?P<new>\d+)점으로 변경했습니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Changed <@{m['user']}>'s credit score from {m['old']} to {m['new']}. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^<@(?P<user>\d+)> 신용점수를 (?P<old>\d+)점에서 (?P<new>\d+)점으로 변경했습니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Changed <@{m['user']}>'s credit score from {m['old']} to {m['new']}. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^<@(?P<user>\d+)> 신용점수 (?P<old>\d+)점 → (?P<new>\d+)점 \((?P<delta>[^)]+)점 반영\)\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"<@{m['user']}>'s credit score changed from {m['old']} to {m['new']} ({m['delta']}). Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^<@(?P<user>\d+)> 계좌를 (?P<state>.+)$", re.S
        ),
        lambda m: f"Account for <@{m['user']}> "
        + m["state"].replace("동결했습니다", "was frozen")
        .replace("해제했습니다", "was unfrozen")
        .replace("미체결 주식 주문", "open stock orders")
        .replace("건을 취소했습니다", "were canceled"),
    ),
    (
        re.compile(
            r"^(?P<currency>.+) 통화량: (?P<amount>[\d,]+) (?P<symbol>.+) \(전체 계좌의 지갑 \+ 예금 합계\)\.$",
            re.S,
        ),
        lambda m: f"{m['currency']} supply: {m['amount']} {m['symbol']} (wallet + deposit totals across all accounts).",
    ),
    (
        re.compile(
            r"^신규 대출 기본 기간을 (?P<days>\d+)일로 설정했습니다\.$",
            re.S,
        ),
        lambda m: f"Set the default term for new loans to {m['days']} days.",
    ),
    (
        re.compile(
            r"^대출 1회 연장 기간 (?P<days>\d+)일 · 최대 (?P<limit>\d+)회로 설정했습니다\.$",
            re.S,
        ),
        lambda m: f"Set each loan extension to {m['days']} days, up to {m['limit']} times.",
    ),
    (
        re.compile(
            r"^\*\*(?P<name>.+) 신규 상장\*\*\n(?P<description>.*?)\n기준가 (?P<price>[\d,]+) · 초기 발행 (?P<shares>[\d,]+)주$",
            re.S,
        ),
        lambda m: f"**{m['name']} new listing**\n{m['description']}\nReference price {m['price']} · Initial issue {m['shares']} shares",
    ),
    (
        re.compile(
            r"^\*\*(?P<name>.+) 종목 소개 수정\*\*\n(?P<description>.*)$",
            re.S,
        ),
        lambda m: f"**{m['name']} stock description updated**\n{m['description']}",
    ),
    (
        re.compile(
            r"^\*\*\[시장 뉴스(?P<stock> · .+)?\] (?P<title>.+)\*\*\n(?P<content>.*)$",
            re.S,
        ),
        lambda m: f"**[Market news{m['stock'] or ''}] {m['title']}**\n{m['content']}",
    ),
    (
        re.compile(
            r"^플래티넘 이상 신용대출 추가 한도를 (?P<amount>[\d,]+)벨로 설정했습니다\.$",
            re.S,
        ),
        lambda m: f"Set the additional credit limit for Platinum tier and above to {m['amount']} Bell.",
    ),
    (
        re.compile(
            r"^VIP 예금 추가 일일 이자율을 (?P<rate>.+)%p로 설정했습니다\.$",
            re.S,
        ),
        lambda m: f"Set the VIP additional daily deposit interest rate to {m['rate']} percentage points.",
    ),
    (
        re.compile(
            r"^(?P<tier>.+) 보관 한도를 (?P<capacity>[\d,]+)개로 설정했습니다\.$",
            re.S,
        ),
        lambda m: f"Set the {m['tier']} storage limit to {m['capacity']} items.",
    ),
    (
        re.compile(
            r"^대출 #(?P<id>\d+) 신청을 접수했습니다\. 총 한도 (?P<limit>[\d,]+)벨, 승인 대기 포함 남은 한도 (?P<available>[\d,]+)벨입니다\. 관리자 승인을 기다려 주세요\.$",
            re.S,
        ),
        lambda m: f"Loan application #{m['id']} submitted. Total limit: {m['limit']} Bell; remaining limit, including pending applications: {m['available']} Bell. Waiting for administrator approval.",
    ),
    (
        re.compile(
            r"^은행 의뢰 #(?P<id>\d+)을 접수했습니다: (?P<item>.+) (?P<quantity>[\d,]+)개\. 은행에서 확인 후 답변합니다\.$",
            re.S,
        ),
        lambda m: f"Bank request #{m['id']} submitted: {m['quantity']} × {m['item']}. The bank will review it and respond.",
    ),
    (
        re.compile(
            r"^은행 의뢰 #(?P<id>\d+) 상태를 (?P<status>.+)로 변경했습니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Changed bank request #{m['id']} to {m['status']}. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^<@(?P<user>\d+)>에게 (?P<amount>[\d,]+) (?P<currency>.+)를 (?P<operation>지급|회수)합니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"{'Granting' if m['operation'] == '지급' else 'Removing'} {m['amount']} {m['currency']} for <@{m['user']}>. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^(?P<operation>지급|회수) 완료: <@(?P<user>\d+)> · (?P<amount>[\d,]+) (?P<currency>.+) · 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"{'Granted' if m['operation'] == '지급' else 'Removed'} {m['amount']} {m['currency']} for <@{m['user']}>. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^<@(?P<user>\d+)> 은행 보관 아이템 (?P<operation>입고|반환) 기록 완료: (?P<item>.+) (?P<quantity>[\d,]+)개 · 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Recorded {m['quantity']} × {m['item']} as {'stored' if m['operation'] == '입고' else 'returned'} at the bank for <@{m['user']}>. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^(?P<item>.+) 재화를 비활성화합니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Disable currency {m['item']}? Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^게임 내 확인된 (?P<item>.+) (?P<quantity>[\d,]+)개를 <@(?P<user>\d+)>의 은행 보관 기록에 추가합니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Add {m['quantity']} × {m['item']} to <@{m['user']}>'s bank storage record, after in-game verification. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^게임 내 반환을 확인한 (?P<item>.+) (?P<quantity>[\d,]+)개를 <@(?P<user>\d+)>의 은행 보관 기록에서 제거합니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Remove {m['quantity']} × {m['item']} from <@{m['user']}>'s bank storage record after confirming the in-game return. Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^(?P<stock>.+) (?P<shares>[\d,]+)주를 <@(?P<user>\d+)>에게 발행합니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Issue {m['shares']} shares of {m['stock']} to <@{m['user']}>? Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^(?P<stock>.+) <@(?P<user>\d+)> 보유분 (?P<shares>[\d,]+)주를 소각합니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Burn {m['shares']} shares of {m['stock']} held by <@{m['user']}>? Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^(?P<stock>.+) 상장을 폐지하고 미체결 주문을 취소합니다\. 사유: (?P<reason>.*)$",
            re.S,
        ),
        lambda m: f"Delist {m['stock']} and cancel its open orders? Reason: {m['reason']}",
    ),
    (
        re.compile(
            r"^\*\*(?P<stock>.+?) 평가 저장\*\*\n기본 (?P<base>-?\d+)점 \+ 무작위 (?P<random>[+-]?\d+)점 = 최종 (?P<final>-?\d+)점 · 변동률 (?P<change>[+-]?\d+)% · 기준가 (?P<old>[\d,]+) → (?P<new>[\d,]+)\n21:00 시세 공지 예정\. 평가 #(?P<id>\d+)\.$",
            re.S,
        ),
        lambda m: f"**{m['stock']} evaluation saved**\nBase {m['base']} + random {m['random']} = final {m['final']} · change {m['change']}% · reference price {m['old']} → {m['new']}\nMarket update scheduled for 21:00 KST. Evaluation #{m['id']}.",
    ),
    (
        re.compile(
            r"^(?P<name>.+) 관계자를 지정했습니다\. 해당 관계자는 소속 종목 평가에서 제외됩니다\.$",
            re.S,
        ),
        lambda m: f"Assigned {m['name']} as a stock officer. They cannot evaluate stocks they represent.",
    ),
    (
        re.compile(
            r"^(?P<name>.+) 관계자 지정을 해제했습니다\.$", re.S
        ),
        lambda m: f"Removed the stock officer assignment for {m['name']}.",
    ),
    (
        re.compile(
            r"^(?P<name>.+) (?:상장을 폐지하고 미체결 주문을 취소했습니다\. 보유 주식과 기록은 보존됩니다\.|(?P<shares>[\d,]+)주를 <@(?P<user>\d+)>에게 발행했습니다\. 사유: (?P<reason>.*)|<@(?P<user2>\d+)> 보유분 (?P<burn>[\d,]+)주를 소각했습니다\. 사유: (?P<reason2>.*))$",
            re.S,
        ),
        lambda m: (
            f"Delisted {m['name']}; open orders were canceled. Holdings and records were preserved."
            if "상장을" in m[0]
            else f"Issued {m['shares']} shares of {m['name']} to <@{m['user']}>. Reason: {m['reason']}"
            if m["shares"]
            else f"Burned {m['burn']} shares of {m['name']} held by <@{m['user2']}>. Reason: {m['reason2']}"
        ),
    ),
    (
        re.compile(
            r"^시장을 공지했습니다\.$", re.S
        ),
        lambda m: "The market announcement has been posted.",
    ),
    (
        re.compile(r"^평가 점수가 허용 범위를 벗어났습니다\.$", re.S),
        lambda m: "The evaluation score is outside the allowed range.",
    ),
]


def _translate_tier(match: re.Match) -> str:
    tier_names = {
        "브론즈": "Bronze",
        "실버": "Silver",
        "골드": "Gold",
        "플래티넘": "Platinum",
        "에이스": "Ace",
        "VIP": "VIP",
    }
    eligible = {
        "브론즈": "Bronze",
        "실버": "Silver",
        "골드": "Gold",
        "플래티넘": "Platinum",
        "에이스": "Ace",
        "VIP": "VIP",
    }.get(match["eligible"], match["eligible"])
    benefit_text = {
        "입금·출금 가능 · 대출 신청 불가": "Deposits and withdrawals · no loan applications",
        "브론즈 혜택 + 아이템·재료 담보 대출": "Bronze benefits + item/material collateral loans",
        "실버 혜택 + 신용점수 1점당 2,500벨 신용 대출 · 대출 기간 연장": "Silver benefits + credit loans up to 2,500 Bells per credit point · extended loan terms",
        "골드 혜택 + 신용대출 25,000벨 추가 한도 · 은행 의뢰(구매 수수료 30%)": "Gold benefits + 25,000 Bell credit-limit bonus · bank item requests (30% purchase fee)",
        "플래티넘 혜택 + 대출 이자 0.5%p 인하 · 의뢰 수수료 5%p 감소": "Platinum benefits + 0.5 percentage-point lower loan interest · 5-point lower request fee",
        "에이스 혜택 + 예금 이자 0.05%p 추가(기본 0.2%) · VIP 라운지": "Ace benefits + 0.05 percentage-point deposit bonus (0.2% base) · VIP lounge",
    }.get(match["benefits"], match["benefits"])
    output = (
        f"Tier: **{tier_names.get(match['tier'], match['tier'])}** · Credit score {match['score']}/100\n"
        f"Tier requirements met: {eligible} (roles are assigned manually)\n"
        f"Benefits: {benefit_text}\n"
        f"Verified levels: character {match['character_level']} · leaderboard {match['leaderboard_level']}\n"
        f"Bank use: {match['commands']}/5 basic commands · {match['transactions']}/10 completed transactions · "
        f"{match['savings']}/200,000 Bell savings\n"
        f"Credit limit {match['limit']} Bell · used {match['used']} Bell · remaining {match['available']} Bell\n"
        f"Bank storage {match['stored']}/{match['capacity']} items · default loan term {match['term']} days · "
        f"extension {match['extension_days']} days/{match['extension_count']} times"
    )
    if match["vip_rate"]:
        output += f"\nVIP additional deposit rate: +{match['vip_rate']} percentage points"
    if match["leader"]:
        output += (
            "\nGuild leader member count qualifies you for Platinum bank benefits. "
            "The bot does not change Discord roles."
        )
    return output + "\nUsers request character levels for administrator verification and assignment; administrators also enter leaderboard levels. Tier roles are assigned manually by server staff regardless of eligibility."


def _translate_market_report(rows: str) -> str:
    translated_groups = []
    for group in rows.split("\n\n"):
        lines = group.splitlines()
        if not lines:
            continue
        first_line = re.fullmatch(
            r"\*\*(?P<stock>.+?)\*\* · (?P<old>[\d,]+) → (?P<new>[\d,]+) "
            r"\((?P<change>[+-]?\d+)%\) · (?P<score>.+)",
            lines[0],
        )
        if first_line:
            score = first_line["score"].replace(
                "점수 미등록 · 무작위 변동", "Unscored · random movement"
            )
            score = re.sub(r"평가 ([+-]?\d+)점", r"Score \1", score)
            lines[0] = (
                f"**{first_line['stock']}** · {first_line['old']} → {first_line['new']} "
                f"({first_line['change']}%) · {score}"
            )
        lines = [STATIC_EN.get(line, line) for line in lines]
        translated_groups.append("\n".join(lines))
    return "\n\n".join(translated_groups)


def _tier_name(name: str) -> str:
    return {
        "브론즈": "Bronze",
        "실버": "Silver",
        "골드": "Gold",
        "플래티넘": "Platinum",
        "에이스": "Ace",
        "VIP": "VIP",
    }.get(name, name)


def _translate_transaction_description(description: str) -> str:
    return {
        "지갑에서 예금": "Wallet to deposit",
        "예금에서 지갑": "Deposit to wallet",
        "송금": "Transfer",
        "환전": "Currency exchange",
        "주식 매수": "Stock purchase",
        "주식 매도": "Stock sale",
        "대출 지급": "Loan payout",
        "대출 상환": "Loan repayment",
        "예금 이자": "Deposit interest",
        "대출 이자": "Loan interest",
    }.get(description, description)


def _translate_rows(rows: str) -> str:
    line_patterns = [
        (
            re.compile(
                r"^#(?P<id>\d+) <@(?P<user>\d+)> · 신청 (?P<level>[\d,]+)"
                r"(?: · 근거: (?P<evidence>.*))?$"
            ),
            lambda m: f"#{m['id']} <@{m['user']}> · requested {m['level']}"
            + (f" · evidence: {m['evidence']}" if m["evidence"] else ""),
        ),
        (
            re.compile(
                r"^\*\*(?P<stock>.+?)\*\* · #(?P<id>\d+) (?P<side>매수|매도) · 지정가 (?P<price>[\d,]+)$"
            ),
            lambda m: f"**{m['stock']}** · #{m['id']} {'Buy' if m['side'] == '매수' else 'Sell'} · limit {m['price']}",
        ),
        (
            re.compile(
                r"^(?P<status>일부 체결|대기 중) · 체결 (?P<filled>[\d,]+)/(?P<total>[\d,]+)주 · 잔량 (?P<remaining>[\d,]+)주$"
            ),
            lambda m: f"{'Partially filled' if m['status'] == '일부 체결' else 'Open'} · filled {m['filled']}/{m['total']} shares · remaining {m['remaining']} shares",
        ),
        (
            re.compile(
                r"^#(?P<id>\d+) (?P<kind>담보|신용) · 원금 (?P<principal>[\d,]+) · 남은 원리금 (?P<due>[\d,]+) · 일 (?P<rate>.+)% · (?P<status>[^·]+)(?P<extra>(?: · .*)?)$"
            ),
            lambda m: f"#{m['id']} {'Collateral' if m['kind'] == '담보' else 'Credit'} · principal {m['principal']} · remaining balance {m['due']} · daily {m['rate']}% · {STATIC_EN.get(m['status'].strip(), m['status'].strip())}"
            + m["extra"].replace("만기 ", "due ").replace("담보 ", "collateral ").replace("개 · 확인 가치 ", " items · verified value ").replace("개", " items").replace("벨", " Bell"),
        ),
        (
            re.compile(
                r"^#(?P<id>\d+) <@(?P<user>\d+)> · (?P<tier>[^·]+) · (?P<type>신용|담보(?: (?P<item>.+) (?P<quantity>[\d,]+)개)?) · (?P<amount>[\d,]+)벨$"
            ),
            lambda m: f"#{m['id']} <@{m['user']}> · {_tier_name(m['tier'])} · "
            + ("Credit" if m["type"] == "신용" else f"Collateral {m['quantity']} × {m['item']}")
            + f" · {m['amount']} Bell",
        ),
        (
            re.compile(
                r"^#(?P<id>\d+) <@(?P<user>\d+)> · (?P<item>.+) (?P<quantity>[\d,]+)개 · (?P<status>.+?)(?: · (?P<note>.*))?$"
            ),
            lambda m: f"#{m['id']} <@{m['user']}> · {m['quantity']} × {m['item']} · {STATIC_EN.get(m['status'], m['status'])}"
            + (f" · {m['note']}" if m['note'] else ""),
        ),
        (
            re.compile(
                r"^#(?P<id>\d+) · (?P<item>.+) (?P<quantity>[\d,]+)개 · (?P<status>.+?)(?: · (?P<note>.*))?$"
            ),
            lambda m: f"#{m['id']} · {m['quantity']} × {m['item']} · {STATIC_EN.get(m['status'], m['status'])}"
            + (f" · {m['note']}" if m['note'] else ""),
        ),
        (
            re.compile(
                r"^(?P<name>.+): (?P<quantity>[\d,]+)개$"
            ),
            lambda m: f"{m['name']}: {m['quantity']} items",
        ),
        (
            re.compile(
                r"^\*\*(?P<name>.+)\*\* \((?P<symbol>.+)\) · 환전가치 (?P<value>.+?)(?P<base> · 기본재화)? · 일 예금 (?P<deposit>.+)% · 일 대출 (?P<loan>.+)%$"
            ),
            lambda m: f"**{m['name']}** ({m['symbol']}) · exchange value {m['value']}{' · base currency' if m['base'] else ''} · daily deposit {m['deposit']}% · daily loan {m['loan']}%",
        ),
        (
            re.compile(
                r"^<t:(?P<timestamp>\d+):R> · (?P<description>.+) · (?P<amount>[\d,]+) (?P<currency>.+?)(?: \(수수료 (?P<fee>[\d,]+)\))?$"
            ),
            lambda m: f"<t:{m['timestamp']}:R> · {_translate_transaction_description(m['description'])} · {m['amount']} {m['currency']}"
            + (f" (fee {m['fee']})" if m['fee'] else ""),
        ),
    ]
    translated = []
    for row in rows.splitlines():
        for pattern, render in line_patterns:
            match = pattern.fullmatch(row)
            if match:
                row = render(match)
                break
        row = re.sub(
            r"\*\*(.+?)\*\* \((.+?)\) · 지갑 (.+?) · 예금 (.+)$",
            r"**\1** (\2) · wallet \3 · deposit \4",
            row,
        )
        row = re.sub(r"^(?P<rank>\d+)\. <@(?P<user>\d+)> · (?P<total>[\d,]+) (?P<symbol>.+)$",
                     r"\g<rank>. <@\g<user>> · \g<total> \g<symbol>", row)
        row = row.replace("등록된 계좌가 없습니다.", "No registered accounts were found.")
        translated.append(row)
    return "\n".join(translated)


def translate_known_text(text: str, language: str) -> str:
    if language != "en":
        return text
    exact = STATIC_EN.get(text)
    if exact is not None:
        return exact
    for pattern, render in PATTERNS:
        match = pattern.fullmatch(text)
        if match:
            return render(match)
    rows = _translate_rows(text)
    if rows != text:
        return rows
    translated = text
    for source, target in LABEL_EN:
        translated = translated.replace(source, target)
    return translated


def translate_message(text: str, language: str) -> str:
    translated = translate_known_text(text, language)
    if language != "en" or not re.search(r"[가-힣]", translated):
        return translated
    if text in STATIC_EN or any(pattern.fullmatch(text) for pattern, _ in PATTERNS):
        return translated
    if _translate_rows(text) != text:
        return translated
    if translated != text:
        return f"English translation is partial; original message:\n{text}"
    return f"English translation unavailable; original message:\n{text}"
