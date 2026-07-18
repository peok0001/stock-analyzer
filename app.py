import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import requests
from requests_ratelimiter import LimiterSession

# --- Page Config ---
st.set_page_config(page_title="Tech Stock Analyzer", layout="wide")
st.title("📈 Scalable Stock Fundamental Analyzer")

# --- Target Ticker Input Box ---
ticker_input = st.text_input("Enter Ticker Symbol (e.g., NVDA, MSFT, AMD):", "NVDA").upper()

class StockAnalyzer:
    def __init__(self, ticker_symbol: str):
        self.ticker_symbol = ticker_symbol
        
        # Anti-Rate-Limit Session: Emulates clean intervals and browser-like structure
        self.session = LimiterSession(per_second=2)
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })
        
        # Inject the specialized rate-limiting session into the Ticker object
        self.ticker = yf.Ticker(self.ticker_symbol, session=self.session)
        
        self.info = self.ticker.info
        self.financials = self.ticker.financials
        self.cashflow = self.ticker.cashflow

    def check_basics(self):
        country = self.info.get('country', 'Unknown')
        avg_volume = self.info.get('averageVolume', 0)
        return {"USA Company": country == "United States", "Country": country, "Avg Volume": f"{avg_volume:,}", "Volume Healthy": avg_volume > 1000000}

    def check_net_income_growth(self):
        if 'Net Income' in self.financials.index:
            net_income = self.financials.loc['Net Income'].iloc[::-1]
            pct_change = net_income.pct_change().dropna()
            is_growing = all(x > 0 for x in pct_change[-2:]) if len(pct_change) >= 2 else False
            return {"Growing": is_growing, "Rates": [f"{x*100:.1f}%" for x in pct_change.tolist()]}
        return {"Growing": False, "Rates": []}

    def check_cash_flow_health(self):
        rev = self.info.get('totalRevenue', 1)
        net_inc = self.info.get('netIncomeToCommon', 1)
        ocf = self.cashflow.loc['Operating Cash Flow'].iloc[0] if 'Operating Cash Flow' in self.cashflow.index else 0
        capex = self.cashflow.loc['Capital Expenditures'].iloc[0] if 'Capital Expenditures' in self.cashflow.index else 0
        fcf = ocf + capex
        return {
            "Conversion": round(ocf / net_inc, 2) if net_inc != 1 else 0,
            "CapEx Intensity": round(abs(capex) / rev, 4),
            "FCF Margin": round(fcf / rev, 4)
        }

    def check_insider_vs_corporate(self):
        repurchases = self.cashflow.loc['Repurchase Of Capital Stock'].iloc[0] if 'Repurchase Of Capital Stock' in self.cashflow.index else 0
        insider_df = self.ticker.insider_transactions
        personal_buys = 0
        if insider_df is not None and not insider_df.empty:
            buys = insider_df[insider_df['Transaction'].str.contains('Purchase', case=False, na=False)]
            personal_buys = buys['Shares'].sum()
        return {"Corporate": abs(repurchases), "Personal": personal_buys}

# --- Pipeline Execution Trigger ---
if st.button("Run Evaluation"):
    with st.spinner("Fetching market telemetry (bypassing blocks)..."):
        try:
            az = StockAnalyzer(ticker_input)
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.subheader("📋 Core Baseline Check")
                basics = az.check_basics()
                st.metric("Country Location", basics["Country"], delta="Valid USA" if basics["USA Company"] else "Non-USA", delta_color="normal" if basics["USA Company"] else "inverse")
                st.metric("Avg Daily Volume", basics["Avg Volume"], delta="Liquidity OK" if basics["Volume Healthy"] else "Low Volume Warning")
                
                st.subheader("📉 Income Engine")
                inc = az.check_net_income_growth()
                st.write(f"**YoY Growth Trend:** {'✅ Growing' if inc['Growing'] else '❌ Stagnating/Declining'}")
                st.write(f"Recent Growth Track: {inc['Rates']}")

            with col2:
                st.subheader("💸 Cash Quality Metrics")
                cf = az.check_cash_flow_health()
                st.metric("Cash Conversion Ratio (Target > 1.0)", f"{cf['Conversion']}x")
                st.metric("CapEx Intensity (SaaS < 8% | Semi 15-25%)", f"{cf['CapEx Intensity']*100:.2f}%")
                st.metric("Free Cash Flow Margin (Healthy > 15%)", f"{cf['FCF Margin']*100:.2f}%")

            with col3:
                st.subheader("🏛️ Capital Deployment & Allocation")
                cap = az.check_insider_vs_corporate()
                st.metric("Corporate Buybacks (Company Money)", f"${cap['Corporate']:,}")
                st.metric("Individual Insider Accumulation", f"{cap['Personal']:,} Shares")
                
                st.subheader("🎯 Market Views")
                st.write(f"**Forward PE:** {az.info.get('forwardPE', 'N/A')}x")
                st.write(f"**PEG Ratio:** {az.info.get('pegRatio', 'N/A')}")
                st.write(f"**Consensus Target Mean:** ${az.info.get('targetMeanPrice', 'N/A')}")
            
            st.write("---")
            st.subheader("📰 Recent Strategic Catalysts & Narrative Streams")
            for article in az.ticker.news[:3]:
                st.markdown(f"- **[{article.get('title')}]({article.get('link')})** ({article.get('publisher')})")
                
        except Exception as e:
            st.error(f"Execution Failure: {e}")
