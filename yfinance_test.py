# Ticker: single ticker data
# Tickers: multiple tickers' data
# download: download market data for multiple tickers
# Market: get information about a market
# WebSocket and AsyncWebSocket: live streaming data
# Search: quotes and news from search
# Sector and Industry: sector and industry information
# EquityQuery and Screener: build query to screen market

import yfinance as yf

# Create a ticker object
import yfinance as yf
apple = yf.Ticker("AAPL")

apple.info

# Get stock information
info = apple.info
print("Ticker Symbol:", info.get("symbol"))
print("Company Name:", info.get("longName"))
print("Current Price:", info.get("currentPrice"))

# Get historical market data (2020 to 2024)
history = apple.history(peri
od="5mo")
print("\nRecent Closing Prices:")
print(history["Close"].tail(5))

#Get news from search
import yfinance as yf

# Get 10 news articles about Apple
news = yf.download("AAPL", period="1mo")
print(news)

dat = yf.tickers('AAPL','MSFT') # how to get multiple at once?
# yfinance.Ticker is a class that represents a single ticker symbol.
# yfinance.Tickers is a class that represents multiple ticker symbols.
# yfinance.download is a function that downloads market data for multiple tickers.
# yfinance.Market is a class that gets information about a market.
# yfinance.WebSocket and yfinance.AsyncWebSocket are classes for live streaming data.
# yfinance.Search is a class that gets quotes and news from search.
# yfinance.Sector and yfinance.Industry are classes for sector and industry information.
# yfinance.EquityQuery and yfinance.Screener are classes for building queries to screen markets.

# Show me an example - get multiple tickers for AAPL and MSFT
# Write the code below


# Get stock information
inf = dat.info.get("symbol")
print("Ticker Symbol:", inf.get("symbol"))
print("Company Name:", inf.get("longName"))
print("Current Price:", inf.get("currentPrice"))


ticker = yf.Ticker('INFY')
ticker.info.get('longName')
tickers.tickers['MSFT'].info.get("symbol")
yf.download(['MSFT', 'AAPL', 'GOOG'], period='1mo')




