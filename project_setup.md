# Objective
Main objective is when user clicks a button of today's stocks, show them today's major stocks listed in NSE, BSE, NIFTY, when searched about a particular stock or multiple stocks, provide the data of the stock on how it was performing over the timeline. Another feature is give intellingent buy/sell recommendations based on the data.

# Example 1:
User: "What is the price of apple and microsoft for the past 3 days?"
Agent turn 1: "I will use the stock_symbol tool to get the ticker symbols of apple and microsoft."
Agent turn 2: "The ticker symbol of apple is AAPL and the ticker symbol of microsoft is MSFT."
Agent turn 3: "I will use the yfinance_check tool to get the historical data of apple and microsoft for the past 3 days."
Agent turn 4: "The historical data of apple and microsoft for the past 3 days is as follows:"

# Example 2:
User: Compare the performance of Reliance and TCS over the past 6 months
Agent turn 1: "I will use the stock_symbol tool to get the ticker symbols of Reliance and TCS."
Agent turn 2: "The ticker symbol of Reliance is RELIANCE and the ticker symbol of TCS is TCS."
Agent turn 3: "I will use the yfinance_check tool to get the historical data of Reliance and TCS for the past 6 months."
Agent turn 4: "The historical data of Reliance and TCS for the past 6 months is as follows:"
Agent turn 5: "Based on the historical data of Reliance and TCS, here is the performance comparison:" {It should leverage math tools to make the comparison}



# Tools required
1. stock_symbol - The tool should get the all the company names that are provided by the user, then the tool should give the ticker symbol of the company. If more than one company is found, it should return all the ticker symbols. The mapping of company to ticker could be through a csv file which should be present in the directory. 
2. yfinance_check - This tool should get the historical data of the stock from the ticker symbols from the above stock_symbol tool, and plot the data in a graph along with the current price of the stock. It should also give the buy/sell recommendation based on the data.
3. fetch_today's_stocks - This tool should get the all the stocks listed in NSE, BSE, NIFTY and provide the data of the stocks that are currently performing well.
4. Math_tools - Have all the basic math calculation tools. 
5. CRUD_tools - This tool should have all the basic CRUD operations for data manipulation.

# MCP server should contain the tools listed above
All the tools mentioned above should be written in python and should be able to run in the MCP server. This MCP server should be called by a MCP client.

# UI
Use prefab to get the output from the MCP server and display it in a web page.

