import streamlit as st
import yfinance as yf
import pandas as pd
import ta
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import feedparser
from datetime import datetime, timedelta
import numpy as np
import io
import requests
import time

# ========== إعداد الصفحة مع تحديث تلقائي وإعادة تحميل عند العودة ==========
st.set_page_config(page_title="محلل الأسهم المتطور", layout="wide", initial_sidebar_state="expanded")

# تحديث تلقائي كل 5 دقائق
st.markdown('<meta http-equiv="refresh" content="300">', unsafe_allow_html=True)

# إعادة تحميل الصفحة عند العودة إليها (يحل مشكلة الصفحة البيضاء)
st.markdown("""
<script>
document.addEventListener("visibilitychange", function() {
    if (!document.hidden) {
        location.reload();
    }
});
</script>
""", unsafe_allow_html=True)

# ========== إعداد الثيم (ليلي/نهاري) ==========
if 'theme' not in st.session_state:
    st.session_state.theme = 'dark'

def toggle_theme():
    st.session_state.theme = 'light' if st.session_state.theme == 'dark' else 'dark'

st.sidebar.button("🌓 تبديل الوضع", on_click=toggle_theme)

if st.session_state.theme == 'dark':
    template = 'plotly_dark'
    bg_color = '#0e1117'
    text_color = 'white'
else:
    template = 'plotly_white'
    bg_color = 'white'
    text_color = 'black'

# ========== دعم اللغة العربية مع الثيم ==========
st.markdown(f"""
<style>
    .reportview-container .main .block-container {{
        direction: rtl;
        text-align: right;
    }}
    .st-bb, .st-at, .st-ae, .st-af, .st-ag, .st-ah, .st-ai, .st-aj {{
        direction: rtl;
        text-align: right;
    }}
    .st-ax {{
        direction: rtl;
    }}
    .css-1d391kg, .css-1v3fvcr {{
        background-color: {bg_color};
        color: {text_color};
    }}
</style>
""", unsafe_allow_html=True)

st.title("📊 منصة التحليل الفني والمالي المتطورة - النسخة العربية")
st.markdown("---")

# ========== إعداد DeepSeek API ==========
DEEPSEEK_API_KEY = "sk-1e3013465993441dbcc8330396617f7b"
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"

def ask_deepseek(prompt):
    try:
        response = requests.post(
            DEEPSEEK_API_URL,
            headers={
                "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "deepseek-chat",
                "messages": [
                    {"role": "system", "content": "أنت محلل مالي خبير تجيب باللغة العربية."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.7,
                "max_tokens": 800
            },
            timeout=30
        )
        if response.status_code == 200:
            return response.json()["choices"][0]["message"]["content"]
        else:
            return f"⚠️ خطأ {response.status_code}: {response.text}"
    except Exception as e:
        return f"⚠️ فشل الاتصال: {str(e)}"

# اختبار الاتصال
try:
    test_resp = requests.get("https://api.deepseek.com/v1/models", 
                              headers={"Authorization": f"Bearer {DEEPSEEK_API_KEY}"}, timeout=5)
    ai_available = test_resp.status_code == 200
except:
    ai_available = False

if ai_available:
    st.sidebar.success("✅ DeepSeek متصل وجاهز")
else:
    st.sidebar.warning("⚠️ DeepSeek غير متاح")

# ========== دوال التحليل ==========

def analyze_indicator(indicator_name, value, additional_params=None):
    """تحليل مؤشر فني وإعطاء تعليق مبسط مع معالجة Series."""
    comment = ""
    if isinstance(value, pd.Series):
        value = value.item() if not value.empty else None
    if value is None:
        return "⚠️ قيمة غير متوفرة"
    
    if indicator_name == "RSI":
        if value < 30:
            comment = "🔵 **إيجابي قوي:** المؤشر في منطقة ذروة البيع (أقل من 30)، قد يكون هناك ارتداد صاعد قريباً."
        elif value > 70:
            comment = "🔴 **سلبي:** المؤشر في منطقة ذروة الشراء (أعلى من 70)، قد يكون هناك تصحيح هابط قريباً."
        else:
            comment = "🟡 **محايد:** المؤشر في منطقة طبيعية (بين 30 و70)، لا توجد إشارة قوية."
    elif indicator_name == "MACD":
        macd, signal = value[0], value[1]
        macd = macd.item() if isinstance(macd, pd.Series) else float(macd)
        signal = signal.item() if isinstance(signal, pd.Series) else float(signal)
        if macd > signal:
            comment = "🟢 **إيجابي:** خط MACD فوق خط Signal، يشير إلى زخم صاعد."
        else:
            comment = "🔴 **سلبي:** خط MACD تحت خط Signal، يشير إلى زخم هابط."
    elif indicator_name == "Stochastic":
        k, d = value[0], value[1]
        k = k.item() if isinstance(k, pd.Series) else float(k)
        d = d.item() if isinstance(d, pd.Series) else float(d)
        if k < 20 and d < 20:
            comment = "🔵 **إيجابي قوي:** المؤشر في منطقة ذروة البيع (أقل من 20)، قد يكون هناك ارتداد."
        elif k > 80 and d > 80:
            comment = "🔴 **سلبي:** المؤشر في منطقة ذروة الشراء (أعلى من 80)، قد يكون هناك تصحيح."
        else:
            comment = "🟡 **محايد:** المؤشر في منطقة طبيعية."
    elif indicator_name == "ADX":
        adx = value.item() if isinstance(value, pd.Series) else float(value)
        if adx > 25:
            comment = "⚡ **اتجاه قوي:** قيمة ADX أكبر من 25، يشير إلى وجود اتجاه قوي (صاعد أو هابط حسب المؤشرات الأخرى)."
        else:
            comment = "🟡 **اتجاه ضعيف:** قيمة ADX أقل من 25، السوق في حالة تذبذب أو اتجاه ضعيف."
    elif indicator_name == "Bollinger Bands":
        price, upper, lower = value[0], value[1], value[2]
        price = price.item() if isinstance(price, pd.Series) else float(price)
        upper = upper.item() if isinstance(upper, pd.Series) else float(upper)
        lower = lower.item() if isinstance(lower, pd.Series) else float(lower)
        if price >= upper:
            comment = "🔴 **تنبيه:** السعر قريب من الحد العلوي، قد يكون في منطقة تشبع شرائي."
        elif price <= lower:
            comment = "🔵 **تنبيه:** السعر قريب من الحد السفلي، قد يكون في منطقة تشبع بيعي."
        else:
            comment = "🟡 **محايد:** السعر داخل النطاق الطبيعي."
    elif indicator_name == "SMA/EMA":
        sma20, sma50 = value[0], value[1]
        sma20 = sma20.item() if isinstance(sma20, pd.Series) else float(sma20)
        sma50 = sma50.item() if isinstance(sma50, pd.Series) else float(sma50)
        if sma20 > sma50:
            comment = "🟢 **إيجابي:** المتوسط القصير (20) فوق الطويل (50) - تقاطع ذهبي محتمل."
        else:
            comment = "🔴 **سلبي:** المتوسط القصير (20) تحت الطويل (50) - تقاطع مميت محتمل."
    elif indicator_name == "Fibonacci":
        comment = "📊 مستويات فيبوناتشي: توفر دعماً ومقاومة محتملة عند المستويات الرئيسية (23.6%، 38.2%، 50%، 61.8%)."
    elif indicator_name == "Pivot Points":
        price, pivot, r1, s1 = value[0], value[1], value[2], value[3]
        price = price.item() if isinstance(price, pd.Series) else float(price)
        pivot = pivot.item() if isinstance(pivot, pd.Series) else float(pivot)
        r1 = r1.item() if isinstance(r1, pd.Series) else float(r1)
        s1 = s1.item() if isinstance(s1, pd.Series) else float(s1)
        if price > r1:
            comment = "🟢 **إيجابي:** السعر أعلى من المقاومة الأولى (R1)، يشير إلى قوة."
        elif price < s1:
            comment = "🔴 **سلبي:** السعر أدنى من الدعم الأول (S1)، يشير إلى ضعف."
        else:
            comment = "🟡 **محايد:** السعر بين الدعم والمقاومة."
    elif indicator_name == "Volume":
        volume = value.item() if isinstance(value, pd.Series) else float(value)
        avg_volume = float(additional_params.get('avg_volume', 1)) if additional_params else 1
        if volume > avg_volume * 1.5:
            comment = "🔵 **ملاحظة:** حجم تداول أعلى من المتوسط، يؤكد قوة الحركة."
        elif volume < avg_volume * 0.5:
            comment = "🟡 **ملاحظة:** حجم تداول أقل من المتوسط، قد تكون الحركة ضعيفة."
        else:
            comment = "🟡 **محايد:** حجم تداول طبيعي."
    return comment

def analyze_fundamental(ticker):
    """تحليل أساسي للشركة بناءً على البيانات المالية من yfinance."""
    try:
        stock = yf.Ticker(ticker)
        info = stock.info
        analysis = []
        if 'trailingPE' in info:
            pe = info['trailingPE']
            if pe is not None:
                if pe < 15:
                    analysis.append("🟢 **مكرر ربحية منخفض (P/E < 15):** السهم قد يكون مقيم بأقل من قيمته.")
                elif pe > 25:
                    analysis.append("🔴 **مكرر ربحية مرتفع (P/E > 25):** السهم قد يكون مبالغ في تقييمه.")
                else:
                    analysis.append("🟡 **مكرر ربحية متوسط (P/E 15-25):** تقييم معقول.")
        if 'earningsQuarterlyGrowth' in info:
            growth = info['earningsQuarterlyGrowth']
            if growth is not None:
                if growth > 0.1:
                    analysis.append(f"🟢 **نمو الأرباح قوي:** {growth*100:.1f}% نمو في الأرباح الفصلية.")
                elif growth > 0:
                    analysis.append(f"🟡 **نمو الأرباح إيجابي لكن ضعيف:** {growth*100:.1f}%.")
                else:
                    analysis.append(f"🔴 **نمو الأرباح سلبي:** {growth*100:.1f}%.")
        if 'returnOnEquity' in info:
            roe = info['returnOnEquity']
            if roe is not None:
                if roe > 0.15:
                    analysis.append(f"🟢 **عائد على حقوق المساهمين ممتاز:** {roe*100:.1f}%.")
                elif roe > 0.05:
                    analysis.append(f"🟡 **عائد على حقوق المساهمين متوسط:** {roe*100:.1f}%.")
                else:
                    analysis.append(f"🔴 **عائد على حقوق المساهمين ضعيف:** {roe*100:.1f}%.")
        if 'debtToEquity' in info:
            dte = info['debtToEquity']
            if dte is not None:
                if dte < 0.5:
                    analysis.append("🟢 **نسبة دين منخفضة:** الشركة أقل اعتماداً على الديون.")
                elif dte < 1.5:
                    analysis.append("🟡 **نسبة دين متوسطة:** مقبولة.")
                else:
                    analysis.append("🔴 **نسبة دين مرتفعة:** مخاطرة مالية مرتفعة.")
        if 'freeCashflow' in info:
            fcf = info['freeCashflow']
            if fcf is not None:
                if fcf > 0:
                    analysis.append("🟢 **تدفق نقدي حر إيجابي:** الشركة تولد نقداً كافياً.")
                else:
                    analysis.append("🔴 **تدفق نقدي حر سلبي:** قد تواجه صعوبات سيولة.")
        if not analysis:
            analysis.append("📊 لا توجد بيانات كافية للتحليل الأساسي.")
        return analysis
    except Exception as e:
        return [f"⚠️ خطأ في التحليل الأساسي: {e}"]

def calculate_fib_levels(high, low):
    diff = high - low
    levels = {
        "0% (قاع)": low,
        "23.6%": low + 0.236 * diff,
        "38.2%": low + 0.382 * diff,
        "50%": low + 0.5 * diff,
        "61.8%": low + 0.618 * diff,
        "100% (قمة)": high,
    }
    return levels

def calculate_pivot_points(high, low, close):
    pivot = (high + low + close) / 3
    r1 = 2 * pivot - low
    s1 = 2 * pivot - high
    r2 = pivot + (high - low)
    s2 = pivot - (high - low)
    r3 = high + 2 * (pivot - low)
    s3 = low - 2 * (high - pivot)
    return {
        "محوري (P)": pivot,
        "مقاومة 1 (R1)": r1,
        "دعم 1 (S1)": s1,
        "مقاومة 2 (R2)": r2,
        "دعم 2 (S2)": s2,
        "مقاومة 3 (R3)": r3,
        "دعم 3 (S3)": s3,
    }

def fetch_news_from_source(source, ticker):
    news = []
    try:
        clean_ticker = ticker.replace('.SR', '').replace('=', '').replace('-', '')
        if source == "Google News":
            url = f"https://news.google.com/rss/search?q={clean_ticker}+%D8%B3%D9%87%D9%85&hl=ar&gl=SA&ceid=SA:ar"
        elif source == "Reuters":
            url = "https://www.reutersagency.com/feed/?best-topics=business-finance&post_type=best"
        elif source == "Bloomberg":
            url = "https://feeds.bloomberg.com/markets/news.rss"
        elif source == "Investing.com":
            url = "https://www.investing.com/rss/news.rss"
        else:
            return []
        feed = feedparser.parse(url)
        for entry in feed.entries[:5]:
            news.append({
                'title': entry.title,
                'link': entry.link,
                'source': source,
                'published': entry.published if hasattr(entry, 'published') else ''
            })
    except Exception as e:
        st.warning(f"⚠️ {source} غير متاح: {e}")
    return news

def calculate_ad_line(data):
    try:
        ad = ta.volume.AccDistIndexIndicator(high=data['High'], low=data['Low'], close=data['Close'], volume=data['Volume'])
        return ad.acc_dist_index()
    except:
        return None

def calculate_mfi(data, window=14):
    try:
        mfi = ta.momentum.MFIIndicator(high=data['High'], low=data['Low'], close=data['Close'], volume=data['Volume'], window=window)
        return mfi.money_flow_index()
    except:
        return None

def accumulation_distribution_analysis(data, show_ad, show_mfi, show_rsi, show_macd, show_volume):
    score = 0
    reasons = []
    if show_ad and 'AD' in data.columns and not data['AD'].isnull().all():
        ad_series = data['AD'].dropna()
        if len(ad_series) > 1:
            ad_trend = ad_series.iloc[-1] > ad_series.iloc[-5]
            if ad_trend:
                score += 1
                reasons.append("🟢 خط A/D في ارتفاع (دعم تجميع)")
            else:
                score -= 1
                reasons.append("🔴 خط A/D في انخفاض (دعم تصريف)")
    if show_mfi and 'MFI' in data.columns and not data['MFI'].isnull().all():
        mfi_value = data['MFI'].dropna().iloc[-1]
        if mfi_value < 20:
            score += 1
            reasons.append(f"🟢 MFI منخفض جداً ({mfi_value:.1f})، منطقة ذروة بيع (تجميع محتمل)")
        elif mfi_value > 80:
            score -= 1
            reasons.append(f"🔴 MFI مرتفع جداً ({mfi_value:.1f})، منطقة ذروة شراء (تصريف محتمل)")
        elif mfi_value < 50:
            reasons.append(f"🟡 MFI أقل من 50 ({mfi_value:.1f})، ضغط بيع خفيف")
        else:
            reasons.append(f"🟡 MFI أعلى من 50 ({mfi_value:.1f})، ضغط شراء خفيف")
    if show_volume and 'Volume' in data.columns:
        volume = data['Volume'].squeeze()
        close = data['Close'].squeeze()
        avg_volume = volume.mean()
        last_volume = volume.iloc[-1]
        price_change = close.pct_change().iloc[-1]
        if price_change > 0 and last_volume > avg_volume * 1.2:
            score += 1
            reasons.append("🟢 ارتفاع مع حجم كبير (دعم تجميع)")
        elif price_change < 0 and last_volume > avg_volume * 1.2:
            score -= 1
            reasons.append("🔴 انخفاض مع حجم كبير (دعم تصريف)")
    if show_rsi and 'RSI' in data.columns and not data['RSI'].isnull().all():
        rsi_value = data['RSI'].dropna().iloc[-1]
        if rsi_value < 30:
            score += 1
            reasons.append(f"🟢 RSI منخفض ({rsi_value:.1f})، منطقة ذروة بيع")
        elif rsi_value > 70:
            score -= 1
            reasons.append(f"🔴 RSI مرتفع ({rsi_value:.1f})، منطقة ذروة شراء")
    if show_macd and 'MACD' in data.columns and 'MACD_signal' in data.columns:
        macd = data['MACD'].dropna().iloc[-1]
        signal = data['MACD_signal'].dropna().iloc[-1]
        if macd > signal:
            score += 1
            reasons.append("🟢 MACD فوق Signal (زخم إيجابي)")
        else:
            score -= 1
            reasons.append("🔴 MACD تحت Signal (زخم سلبي)")
    if score >= 2:
        result = "📈 **تجميع (Accumulation)** - ضغط شرائي قوي، السهم في مرحلة تجميع."
    elif score <= -2:
        result = "📉 **تصريف (Distribution)** - ضغط بيعي قوي، السهم في مرحلة تصريف."
    else:
        result = "⚖️ **محايد (Neutral)** - لا توجد إشارة قوية على تجميع أو تصريف."
    return result, reasons

# ========== قائمة الأسواق ==========
market_symbols = {
    "🇸🇦 السعودية": ["2222.SR", "2010.SR", "1180.SR"],
    "🇺🇸 أمريكا": ["AAPL", "MSFT", "GOOGL", "TSLA"],
    "🇶🇦 قطر": ["QNBK.QA", "QIBK.QA"],
    "🇦🇪 الإمارات": ["EMAAR.DU", "FAB.AD"],
    "🛢️ نفط": ["CL=F", "BZ=F"],
    "🏅 معادن": ["GC=F", "SI=F"],
    "💱 عملات": ["EURUSD=X", "GBPUSD=X"],
    "₿ عملات رقمية": ["BTC-USD", "ETH-USD"],
}

# ========== الشريط الجانبي ==========
with st.sidebar:
    st.header("🔧 إعدادات التحليل")
    market = st.selectbox("اختر السوق", list(market_symbols.keys()))
    ticker_input = st.text_input("أدخل رمز السهم (للمقارنة أدخل رموزاً مفصولة بفواصل)", value=market_symbols[market][0]).upper()
    tickers = [t.strip() for t in ticker_input.split(',')]
    
    if len(tickers) == 1 and market == "🇸🇦 السعودية" and "." not in tickers[0] and tickers[0].isdigit():
        tickers[0] = f"{tickers[0]}.SR"
        st.success(f"✅ تم تحويل الرمز إلى {tickers[0]}")
    
    st.subheader("📅 الفترة الزمنية")
    period_options = {
        "أسبوع": 7,
        "شهر": 30,
        "3 أشهر": 90,
        "6 أشهر": 180,
        "سنة": 365,
        "مخصص": None
    }
    selected_period = st.selectbox("اختر الفترة", list(period_options.keys()), index=1)
    end_date = datetime.now().date()
    if selected_period != "مخصص":
        days = period_options[selected_period]
        start_date = end_date - timedelta(days=days)
        st.info(f"تم اختيار {selected_period} تلقائياً: من {start_date} إلى {end_date}")
    else:
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input("من تاريخ", datetime(2023, 1, 1))
        with col2:
            end_date = st.date_input("إلى تاريخ", datetime.now())
    
    st.subheader("📊 المؤشرات الفنية")
    show_rsi = st.checkbox("RSI", True)
    show_macd = st.checkbox("MACD", True)
    show_bb = st.checkbox("Bollinger Bands", True)
    show_stoch = st.checkbox("Stochastic", False)
    show_adx = st.checkbox("ADX", False)
    show_volume = st.checkbox("Volume (حجم التداول)", False)
    show_sma = st.checkbox("SMA", False)
    show_ema = st.checkbox("EMA", False)
    show_ad = st.checkbox("مؤشر التراكم/التوزيع (A/D)", False)
    show_mfi = st.checkbox("مؤشر تدفق الأموال (MFI)", False)
    
    st.subheader("📐 مؤشرات مخصصة")
    show_fib = st.checkbox("فيبوناتشي (تصحيح)", False)
    show_pivot = st.checkbox("نقاط محورية (Pivot Points)", False)
    
    st.subheader("🔔 تنبيه السعر")
    alert_price = st.number_input("أدخل السعر المستهدف للتنبيه", value=0.0, step=0.01)
    
    st.subheader("💾 حفظ البيانات")
    save_format = st.radio("صيغة الحفظ", ["Excel", "CSV"])
    
    # ========== إضافة رفع الملفات ==========
    st.subheader("📎 إرفاق ملف للتحليل")
    uploaded_file = st.file_uploader("اختر ملف CSV أو Excel", type=['csv', 'xlsx'])
    if uploaded_file is not None:
        try:
            if uploaded_file.name.endswith('.csv'):
                df_uploaded = pd.read_csv(uploaded_file)
            else:
                df_uploaded = pd.read_excel(uploaded_file)
            st.success("✅ تم رفع الملف بنجاح")
            st.dataframe(df_uploaded.head())
        except Exception as e:
            st.error(f"خطأ في قراءة الملف: {e}")
    
    analyze_btn = st.button("🔍 تحليل", type="primary", use_container_width=True)

# ========== التحليل الرئيسي ==========
if analyze_btn:
    data_dict = {}
    for ticker in tickers:
        with st.spinner(f"جاري تحميل بيانات {ticker}..."):
            try:
                start_str = start_date.strftime("%Y-%m-%d")
                end_str = end_date.strftime("%Y-%m-%d")
                data = yf.download(ticker, start=start_str, end=end_str, progress=False)
                if not data.empty:
                    data_dict[ticker] = data
                else:
                    st.warning(f"⚠️ لا توجد بيانات للرمز {ticker}")
            except Exception as e:
                st.error(f"خطأ في تحميل {ticker}: {e}")
    
    if not data_dict:
        st.error("❌ لا توجد بيانات لأي رمز.")
        st.stop()
    
    if len(tickers) > 1:
        st.subheader("📈 مقارنة الأسهم")
        fig_compare = go.Figure()
        for ticker, data in data_dict.items():
            fig_compare.add_trace(go.Scatter(x=data.index, y=data['Close'], mode='lines', name=ticker))
        fig_compare.update_layout(title="مقارنة الإغلاقات", template=template, height=500)
        st.plotly_chart(fig_compare, use_container_width=True)
    
    for ticker, data in data_dict.items():
        st.markdown(f"---")
        st.header(f"📌 تحليل {ticker}")
        
        close = data['Close'].squeeze()
        high = data['High'].squeeze()
        low = data['Low'].squeeze()
        volume = data['Volume'] if 'Volume' in data.columns else None
        data_len = len(data)
        
        if show_rsi:
            if data_len >= 14:
                data['RSI'] = ta.momentum.rsi(close, window=14)
            else:
                st.warning(f"⚠️ بيانات {ticker} أقل من 14 يوم، لا يمكن حساب RSI.")
                show_rsi = False
        if show_macd:
            if data_len >= 26:
                macd_obj = ta.trend.MACD(close)
                data['MACD'] = macd_obj.macd()
                data['MACD_signal'] = macd_obj.macd_signal()
                data['MACD_diff'] = macd_obj.macd_diff()
            else:
                st.warning(f"⚠️ بيانات {ticker} أقل من 26 يوم، لا يمكن حساب MACD.")
                show_macd = False
        if show_bb:
            if data_len >= 20:
                bb_obj = ta.volatility.BollingerBands(close)
                data['BB_upper'] = bb_obj.bollinger_hband()
                data['BB_middle'] = bb_obj.bollinger_mavg()
                data['BB_lower'] = bb_obj.bollinger_lband()
            else:
                st.warning(f"⚠️ بيانات {ticker} أقل من 20 يوم، لا يمكن حساب Bollinger Bands.")
                show_bb = False
        if show_stoch:
            if data_len >= 14:
                stoch_obj = ta.momentum.StochasticOscillator(high, low, close, window=14, smooth_window=3)
                data['Stoch_%K'] = stoch_obj.stoch()
                data['Stoch_%D'] = stoch_obj.stoch_signal()
            else:
                st.warning(f"⚠️ بيانات {ticker} أقل من 14 يوم، لا يمكن حساب Stochastic.")
                show_stoch = False
        if show_adx:
            if data_len >= 14:
                adx_obj = ta.trend.ADXIndicator(high, low, close, window=14)
                data['ADX'] = adx_obj.adx()
                data['ADX_pos'] = adx_obj.adx_pos()
                data['ADX_neg'] = adx_obj.adx_neg()
            else:
                st.warning(f"⚠️ بيانات {ticker} أقل من 14 يوم، لا يمكن حساب ADX.")
                show_adx = False
        if show_sma:
            if data_len >= 50:
                data['SMA_20'] = ta.trend.sma_indicator(close, window=20)
                data['SMA_50'] = ta.trend.sma_indicator(close, window=50)
            else:
                st.warning(f"⚠️ بيانات {ticker} أقل من 50 يوم، لا يمكن حساب SMA.")
                show_sma = False
        if show_ema:
            if data_len >= 26:
                data['EMA_12'] = ta.trend.ema_indicator(close, window=12)
                data['EMA_26'] = ta.trend.ema_indicator(close, window=26)
            else:
                st.warning(f"⚠️ بيانات {ticker} أقل من 26 يوم، لا يمكن حساب EMA.")
                show_ema = False
        if show_ad:
            try:
                data['AD'] = calculate_ad_line(data)
            except:
                st.warning("⚠️ لا يمكن حساب مؤشر A/D.")
                show_ad = False
        if show_mfi:
            if data_len >= 14:
                data['MFI'] = calculate_mfi(data, window=14)
            else:
                st.warning("⚠️ بيانات أقل من 14 يوم، لا يمكن حساب MFI.")
                show_mfi = False
        
        rows = 1
        if show_volume: rows += 1
        if show_rsi: rows += 1
        if show_macd: rows += 1
        if show_stoch: rows += 1
        if show_adx: rows += 1
        
        row_heights = [0.3] + [0.15]*(rows-1)
        fig = make_subplots(rows=rows, cols=1, shared_xaxes=True,
                            vertical_spacing=0.03, row_heights=row_heights)
        
        row = 1
        fig.add_trace(go.Candlestick(x=data.index,
                                     open=data['Open'],
                                     high=data['High'],
                                     low=data['Low'],
                                     close=data['Close'],
                                     name='السعر'), row=row, col=1)
        if show_bb:
            fig.add_trace(go.Scatter(x=data.index, y=data['BB_upper'],
                                     name='BB أعلى', line=dict(color='red', dash='dot')),
                          row=row, col=1)
            fig.add_trace(go.Scatter(x=data.index, y=data['BB_middle'],
                                     name='BB وسط', line=dict(color='gray')),
                          row=row, col=1)
            fig.add_trace(go.Scatter(x=data.index, y=data['BB_lower'],
                                     name='BB أسفل', line=dict(color='red', dash='dot'),
                                     fill='tonexty', fillcolor='rgba(255,0,0,0.1)'),
                          row=row, col=1)
        if show_sma:
            fig.add_trace(go.Scatter(x=data.index, y=data['SMA_20'],
                                     name='SMA 20', line=dict(color='blue')),
                          row=row, col=1)
            fig.add_trace(go.Scatter(x=data.index, y=data['SMA_50'],
                                     name='SMA 50', line=dict(color='green')),
                          row=row, col=1)
        if show_ema:
            fig.add_trace(go.Scatter(x=data.index, y=data['EMA_12'],
                                     name='EMA 12', line=dict(color='orange')),
                          row=row, col=1)
            fig.add_trace(go.Scatter(x=data.index, y=data['EMA_26'],
                                     name='EMA 26', line=dict(color='purple')),
                          row=row, col=1)
        
        if show_fib:
            max_price = float(data['High'].max())
            min_price = float(data['Low'].min())
            fib_levels = calculate_fib_levels(max_price, min_price)
            for level_name, level_value in fib_levels.items():
                level_val = float(level_value)
                fig.add_hline(y=level_val, line_dash="dash", line_color="gold",
                              annotation_text=level_name, row=row, col=1)
        
        if show_pivot:
            last_high = float(data['High'].iloc[-1])
            last_low = float(data['Low'].iloc[-1])
            last_close = float(data['Close'].iloc[-1])
            pivots = calculate_pivot_points(last_high, last_low, last_close)
            for pivot_name, pivot_value in pivots.items():
                pivot_val = float(pivot_value)
                fig.add_hline(y=pivot_val, line_dash="dot", line_color="cyan",
                              annotation_text=pivot_name, row=row, col=1)
        
        if show_volume and volume is not None:
            row += 1
            fig.add_trace(go.Bar(x=data.index, y=volume.squeeze(),
                                 name='حجم التداول', marker_color='gray'),
                          row=row, col=1)
            fig.update_yaxes(title_text="الحجم", row=row, col=1)
            avg_vol = float(volume.mean())
            last_vol = float(volume.iloc[-1])
            vol_comment = analyze_indicator("Volume", last_vol, {'avg_volume': avg_vol})
            st.info(f"📊 **تحليل حجم التداول:** {vol_comment}")
        
        if show_rsi:
            row += 1
            fig.add_trace(go.Scatter(x=data.index, y=data['RSI'],
                                     name='RSI', line=dict(color='orange')),
                          row=row, col=1)
            fig.add_hline(y=70, line_dash="dash", line_color="red", row=row, col=1)
            fig.add_hline(y=30, line_dash="dash", line_color="green", row=row, col=1)
            fig.update_yaxes(title_text="RSI", row=row, col=1)
            if not data['RSI'].isnull().all():
                last_rsi = data['RSI'].dropna().iloc[-1]
                rsi_comment = analyze_indicator("RSI", last_rsi)
                st.info(f"📊 **تحليل RSI:** {rsi_comment}")
        
        if show_macd:
            row += 1
            fig.add_trace(go.Scatter(x=data.index, y=data['MACD'],
                                     name='MACD', line=dict(color='blue')),
                          row=row, col=1)
            fig.add_trace(go.Scatter(x=data.index, y=data['MACD_signal'],
                                     name='Signal', line=dict(color='red')),
                          row=row, col=1)
            fig.add_trace(go.Bar(x=data.index, y=data['MACD_diff'],
                                 name='Histogram', marker_color='gray'),
                          row=row, col=1)
            fig.update_yaxes(title_text="MACD", row=row, col=1)
            if len(data) >= 2 and not data['MACD'].isnull().all() and not data['MACD_signal'].isnull().all():
                last_macd = data['MACD'].dropna().iloc[-1]
                last_signal = data['MACD_signal'].dropna().iloc[-1]
                macd_comment = analyze_indicator("MACD", (last_macd, last_signal))
                st.info(f"📊 **تحليل MACD:** {macd_comment}")
        
        if show_stoch:
            row += 1
            fig.add_trace(go.Scatter(x=data.index, y=data['Stoch_%K'],
                                     name='Stoch %K', line=dict(color='blue')),
                          row=row, col=1)
            fig.add_trace(go.Scatter(x=data.index, y=data['Stoch_%D'],
                                     name='Stoch %D', line=dict(color='red')),
                          row=row, col=1)
            fig.add_hline(y=80, line_dash="dash", line_color="red", row=row, col=1)
            fig.add_hline(y=20, line_dash="dash", line_color="green", row=row, col=1)
            fig.update_yaxes(title_text="Stochastic", row=row, col=1)
            if not data['Stoch_%K'].isnull().all() and not data['Stoch_%D'].isnull().all():
                last_k = data['Stoch_%K'].dropna().iloc[-1]
                last_d = data['Stoch_%D'].dropna().iloc[-1]
                stoch_comment = analyze_indicator("Stochastic", (last_k, last_d))
                st.info(f"📊 **تحليل Stochastic:** {stoch_comment}")
        
        if show_adx:
            row += 1
            fig.add_trace(go.Scatter(x=data.index, y=data['ADX'],
                                     name='ADX', line=dict(color='black')),
                          row=row, col=1)
            fig.add_trace(go.Scatter(x=data.index, y=data['ADX_pos'],
                                     name='+DI', line=dict(color='green')),
                          row=row, col=1)
            fig.add_trace(go.Scatter(x=data.index, y=data['ADX_neg'],
                                     name='-DI', line=dict(color='red')),
                          row=row, col=1)
            fig.add_hline(y=25, line_dash="dash", line_color="gray", row=row, col=1)
            fig.update_yaxes(title_text="ADX", row=row, col=1)
            if not data['ADX'].isnull().all():
                last_adx = data['ADX'].dropna().iloc[-1]
                adx_comment = analyze_indicator("ADX", last_adx)
                st.info(f"📊 **تحليل ADX:** {adx_comment}")
        
        fig.update_layout(title=f"📈 {ticker} - تحليل فني شامل",
                          template=template, height=200*rows+200, hovermode='x')
        st.plotly_chart(fig, use_container_width=True)
        
        st.subheader("🏦 التحليل الأساسي المالي")
        with st.spinner("جاري تحليل البيانات المالية..."):
            fund_analysis = analyze_fundamental(ticker)
            for line in fund_analysis:
                st.markdown(line)
        
        signals = []
        if show_sma and 'SMA_20' in data.columns and 'SMA_50' in data.columns:
            sma_comment = analyze_indicator("SMA/EMA", (data['SMA_20'].iloc[-1], data['SMA_50'].iloc[-1]))
            signals.append(sma_comment)
        if show_bb and not data['BB_upper'].isnull().all():
            price = data['Close'].iloc[-1]
            upper = data['BB_upper'].iloc[-1]
            lower = data['BB_lower'].iloc[-1]
            bb_comment = analyze_indicator("Bollinger Bands", (price, upper, lower))
            signals.append(bb_comment)
        if signals:
            st.subheader("📢 مؤشرات إضافية")
            for s in signals:
                st.info(s)
        
        if show_ad or show_mfi or show_volume or show_rsi or show_macd:
            st.subheader("📊 تحليل التجميع والتصريف")
            result, reasons = accumulation_distribution_analysis(
                data, show_ad, show_mfi, show_rsi, show_macd, show_volume
            )
            st.markdown(result)
            with st.expander("🔍 تفاصيل التحليل"):
                for r in reasons:
                    st.markdown(r)
        
        # ========== آخر 10 أيام مع زر نسخ ==========
        st.subheader("📋 آخر 10 أيام")
        cols_to_show = ['Close']
        if show_rsi: cols_to_show.append('RSI')
        if show_macd: cols_to_show.extend(['MACD', 'MACD_signal'])
        if show_stoch: cols_to_show.extend(['Stoch_%K', 'Stoch_%D'])
        if show_adx: cols_to_show.extend(['ADX', 'ADX_pos', 'ADX_neg'])
        if show_ad: cols_to_show.append('AD')
        if show_mfi: cols_to_show.append('MFI')
        avail = [c for c in cols_to_show if c in data.columns]
        df_tail = data[avail].tail(10)
        st.dataframe(df_tail, use_container_width=True)
        
        # زر نسخ البيانات
        csv_data = df_tail.to_csv(index=True).encode('utf-8')
        st.download_button(
            label="📋 نسخ البيانات (CSV)",
            data=csv_data,
            file_name=f"{ticker}_last_10_days.csv",
            mime="text/csv",
            help="انسخ هذه البيانات إلى الحافظة"
        )
        
        col1, col2, col3 = st.columns(3)
        with col1:
            last_price = float(data['Close'].iloc[-1])
            st.metric("آخر سعر", f"{last_price:.2f}")
        with col2:
            st.metric("أعلى سعر", f"{float(data['High'].max()):.2f}")
        with col3:
            st.metric("أدنى سعر", f"{float(data['Low'].min()):.2f}")
        
        if alert_price > 0:
            if abs(last_price - alert_price) / alert_price < 0.01:
                st.success(f"🔔 **تنبيه:** السعر الحالي {last_price:.2f} قريب من المستوى المستهدف {alert_price:.2f}!")
            elif last_price >= alert_price:
                st.warning(f"🔔 **تنبيه:** السعر الحالي {last_price:.2f} تجاوز المستوى المستهدف {alert_price:.2f}!")
        
        if st.button(f"💾 حفظ بيانات {ticker}"):
            buffer = io.BytesIO()
            if save_format == "Excel":
                filename = f"{ticker}_data.xlsx"
                with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                    data.to_excel(writer, sheet_name=ticker)
                st.download_button("تحميل الملف", data=buffer.getvalue(), file_name=filename, mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            else:
                filename = f"{ticker}_data.csv"
                csv = data.to_csv().encode('utf-8')
                st.download_button("تحميل الملف", data=csv, file_name=filename, mime="text/csv")
    
    # ========== أخبار متعددة المصادر ==========
    st.markdown("---")
    st.header("📰 آخر الأخبار من مصادر متعددة")
    sources = ["Google News", "Reuters", "Bloomberg", "Investing.com"]
    for source in sources:
        if st.button(f"📡 {source}"):
            with st.spinner(f"جاري جلب أخبار {source}..."):
                news = fetch_news_from_source(source, tickers[0] if tickers else "AAPL")
                if news:
                    st.success(f"تم العثور على {len(news)} خبر من {source}")
                    for i, item in enumerate(news, 1):
                        with st.expander(f"{i}. {item['title']}"):
                            st.write(f"**المصدر:** {item['source']}")
                            if item['published']:
                                st.write(f"**تاريخ النشر:** {item['published']}")
                            st.markdown(f"[رابط الخبر]({item['link']})")
                else:
                    st.warning(f"لا توجد أخبار من {source} حالياً.")
    
    # ========== الذكاء الاصطناعي (DeepSeek) ==========
    if ai_available:
        st.markdown("---")
        st.header("🤖 محادثة مع DeepSeek")
        user_question = st.text_area("✍️ اكتب سؤالك هنا (مثلاً: حلل هذه الأخبار أو فسر الإشارة الفنية):", height=100)
        if st.button("💬 إرسال", key="ai_send"):
            if not user_question.strip():
                st.warning("الرجاء كتابة سؤال أولاً.")
            else:
                with st.spinner("جارٍ التحليل باستخدام DeepSeek..."):
                    context = f"الأسهم المحللة: {', '.join(tickers)}. "
                    if data_dict:
                        last_close = float(data_dict[tickers[0]]['Close'].iloc[-1]) if tickers else 0
                        context += f"آخر سعر للرمز الأول: {last_close:.2f}. "
                    prompt = f"{context}\n\nسؤال المستخدم: {user_question}"
                    response_text = ask_deepseek(prompt)
                    st.markdown("**إجابة DeepSeek:**")
                    st.write(response_text)
    else:
        st.warning("⚠️ الذكاء الاصطناعي غير متاح حالياً.")