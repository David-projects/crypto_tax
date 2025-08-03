from flask import Flask, render_template, request, jsonify, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date, timedelta
import pandas as pd
import os
import requests
import json
from dateutil import parser
import glob
import time

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///crypto_tax.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Database Models
class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    source = db.Column(db.String(50), nullable=False)  # 'bitrue' or 'crypto.com'
    operation = db.Column(db.String(100), nullable=False)
    coin = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    gbp_amount = db.Column(db.Float, nullable=True)
    gbp_price = db.Column(db.Float, nullable=True)
    tax_year = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'date': self.date.strftime('%Y-%m-%d'),
            'source': self.source,
            'operation': self.operation,
            'coin': self.coin,
            'amount': self.amount,
            'gbp_amount': self.gbp_amount,
            'gbp_price': self.gbp_price,
            'tax_year': self.tax_year
        }

class HistoricalPrice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False)
    coin = db.Column(db.String(20), nullable=False)
    gbp_price = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Composite unique constraint to prevent duplicates
    __table_args__ = (db.UniqueConstraint('date', 'coin', name='_date_coin_uc'),)

    def to_dict(self):
        return {
            'id': self.id,
            'date': self.date.strftime('%Y-%m-%d'),
            'coin': self.coin,
            'gbp_price': self.gbp_price
        }

def calculate_balances(transactions):
    """Calculate running balances for transactions"""
    balances = []
    coin_balances = {}
    gbp_balances = {}
    
    for transaction in transactions:
        coin = transaction.coin
        amount = transaction.amount
        gbp_amount = transaction.gbp_amount or 0
        
        # Update coin balance
        if coin not in coin_balances:
            coin_balances[coin] = 0
        coin_balances[coin] += amount
        
        # Update GBP balance
        if coin not in gbp_balances:
            gbp_balances[coin] = 0
        gbp_balances[coin] += gbp_amount
        
        # Add balance info to transaction
        transaction_dict = transaction.to_dict()
        transaction_dict['coin_balance'] = coin_balances[coin]
        transaction_dict['gbp_balance'] = gbp_balances[coin]
        balances.append(transaction_dict)
    
    return balances

def get_uk_tax_year(transaction_date):
    """Get UK tax year for a given date (runs from April 6 to April 5)"""
    year = transaction_date.year
    if transaction_date.month < 4 or (transaction_date.month == 4 and transaction_date.day < 6):
        return year - 1
    return year

def get_gbp_price_for_date(coin, transaction_date):
    """Get GBP price for a crypto on a specific date using local database first, then CoinGecko API"""
    try:
        # First, check if we have the price in our local database
        local_price = HistoricalPrice.query.filter_by(
            date=transaction_date,
            coin=coin.lower()
        ).first()
        
        if local_price:
            print(f"✓ Found LOCAL price for {coin} on {transaction_date}: £{local_price.gbp_price}")
            return local_price.gbp_price
        
        # If not in local database, fetch from CoinGecko API
        # Format date for API
        date_str = transaction_date.strftime('%d-%m-%Y')
        
        # Map common coin symbols to CoinGecko IDs
        coin_mapping = {
            'xrp': 'ripple',
            'cro': 'crypto-com-chain',
            'hbar': 'hedera-hashgraph',
            'dydx': 'dydx',
            'btc': 'bitcoin',
            'eth': 'ethereum',
            'ada': 'cardano',
            'dot': 'polkadot',
            'link': 'chainlink',
            'ltc': 'litecoin',
            'bch': 'bitcoin-cash',
            'xlm': 'stellar',
            'vet': 'vechain',
            'atom': 'cosmos',
            'uni': 'uniswap',
            'aave': 'aave',
            'sushi': 'sushiswap',
            'comp': 'compound-governance-token',
            'mkr': 'maker',
            'yfi': 'yearn-finance'
        }
        
        coin_id = coin_mapping.get(coin.lower(), coin.lower())
        
        # Use CoinGecko API to get historical price
        url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/history"
        params = {
            'date': date_str,
            'localization': 'false'
        }
        
        print(f"Fetching API price for {coin} ({coin_id}) on {date_str}")
        response = requests.get(url, params=params, timeout=15)
        
        if response.status_code == 200:
            data = response.json()
            if 'market_data' in data and 'current_price' in data['market_data']:
                gbp_price = data['market_data']['current_price'].get('gbp', 0)
                if gbp_price and gbp_price > 0:
                    print(f"✓ Found API GBP price for {coin}: £{gbp_price}")
                    
                    # Store in local database for future use
                    try:
                        historical_price = HistoricalPrice(
                            date=transaction_date,
                            coin=coin.lower(),
                            gbp_price=gbp_price
                        )
                        db.session.add(historical_price)
                        db.session.commit()
                        print(f"✓ Stored price in local database")
                    except Exception as e:
                        # Price might already exist, that's okay
                        db.session.rollback()
                        print(f"Note: Price already exists in database")
                    
                    return gbp_price
                else:
                    print(f"✗ No GBP price found for {coin}")
            else:
                print(f"✗ No market data for {coin}")
        else:
            print(f"✗ API error for {coin}: {response.status_code}")
            
    except Exception as e:
        print(f"Error fetching price for {coin} on {transaction_date}: {e}")
    
    return None

def get_current_gbp_price(coin):
    """Get current GBP price as fallback"""
    try:
        # Map common coin symbols to CoinGecko IDs
        coin_mapping = {
            'xrp': 'ripple',
            'cro': 'crypto-com-chain',
            'hbar': 'hedera-hashgraph',
            'dydx': 'dydx',
            'btc': 'bitcoin',
            'eth': 'ethereum',
            'ada': 'cardano',
            'dot': 'polkadot',
            'link': 'chainlink',
            'ltc': 'litecoin',
            'bch': 'bitcoin-cash',
            'xlm': 'stellar',
            'vet': 'vechain',
            'atom': 'cosmos',
            'uni': 'uniswap',
            'aave': 'aave',
            'sushi': 'sushiswap',
            'comp': 'compound-governance-token',
            'mkr': 'maker',
            'yfi': 'yearn-finance'
        }
        
        coin_id = coin_mapping.get(coin.lower(), coin.lower())
        
        # Use CoinGecko API to get current price
        url = f"https://api.coingecko.com/api/v3/simple/price"
        params = {
            'ids': coin_id,
            'vs_currencies': 'gbp'
        }
        
        print(f"Fetching current price for {coin} ({coin_id})")
        response = requests.get(url, params=params, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if coin_id in data and 'gbp' in data[coin_id]:
                gbp_price = data[coin_id]['gbp']
                print(f"✓ Found current GBP price for {coin}: £{gbp_price}")
                return gbp_price
            else:
                print(f"✗ No current price found for {coin}")
        else:
            print(f"✗ API error for current price of {coin}: {response.status_code}")
            
    except Exception as e:
        print(f"Error fetching current price for {coin}: {e}")
    
    return None

def get_batch_gbp_prices(coins):
    """Get current GBP prices for multiple coins in one API call"""
    try:
        # Map common coin symbols to CoinGecko IDs
        coin_mapping = {
            'xrp': 'ripple',
            'cro': 'crypto-com-chain',
            'hbar': 'hedera-hashgraph',
            'dydx': 'dydx',
            'btc': 'bitcoin',
            'eth': 'ethereum',
            'ada': 'cardano',
            'dot': 'polkadot',
            'link': 'chainlink',
            'ltc': 'litecoin',
            'bch': 'bitcoin-cash',
            'xlm': 'stellar',
            'vet': 'vechain',
            'atom': 'cosmos',
            'uni': 'uniswap',
            'aave': 'aave',
            'sushi': 'sushiswap',
            'comp': 'compound-governance-token',
            'mkr': 'maker',
            'yfi': 'yearn-finance'
        }
        
        # Get unique coin IDs
        coin_ids = []
        for coin in coins:
            coin_id = coin_mapping.get(coin.lower(), coin.lower())
            if coin_id not in coin_ids:
                coin_ids.append(coin_id)
        
        if not coin_ids:
            return {}
        
        # Use CoinGecko API to get current prices for all coins at once
        url = f"https://api.coingecko.com/api/v3/simple/price"
        params = {
            'ids': ','.join(coin_ids),
            'vs_currencies': 'gbp'
        }
        
        print(f"Fetching batch prices for {len(coin_ids)} coins: {coin_ids}")
        response = requests.get(url, params=params, timeout=15)
        
        if response.status_code == 200:
            data = response.json()
            prices = {}
            for coin in coins:
                coin_id = coin_mapping.get(coin.lower(), coin.lower())
                if coin_id in data and 'gbp' in data[coin_id]:
                    prices[coin] = data[coin_id]['gbp']
                    print(f"✓ Found price for {coin}: £{data[coin_id]['gbp']}")
                else:
                    print(f"✗ No price found for {coin}")
            return prices
        else:
            print(f"✗ API error for batch prices: {response.status_code}")
            
    except Exception as e:
        print(f"Error fetching batch prices: {e}")
    
    return {}

def get_all_unique_coins():
    """Get all unique coins from existing transactions"""
    coins = db.session.query(Transaction.coin).distinct().all()
    return [coin[0] for coin in coins]

def fetch_historical_prices_for_coins(coins, days_back=90):
    """Fetch historical prices for the last 3 months for given coins"""
    try:
        # Map common coin symbols to CoinGecko IDs
        coin_mapping = {
            'xrp': 'ripple',
            'cro': 'crypto-com-chain',
            'hbar': 'hedera-hashgraph',
            'dydx': 'dydx',
            'btc': 'bitcoin',
            'eth': 'ethereum',
            'ada': 'cardano',
            'dot': 'polkadot',
            'link': 'chainlink',
            'ltc': 'litecoin',
            'bch': 'bitcoin-cash',
            'xlm': 'stellar',
            'vet': 'vechain',
            'atom': 'cosmos',
            'uni': 'uniswap',
            'aave': 'aave',
            'sushi': 'sushiswap',
            'comp': 'compound-governance-token',
            'mkr': 'maker',
            'yfi': 'yearn-finance'
        }
        
        # Calculate date range
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=days_back)
        
        print(f"Fetching historical prices for {len(coins)} coins from {start_date} to {end_date}")
        
        total_prices_fetched = 0
        total_prices_stored = 0
        
        for coin in coins:
            coin_id = coin_mapping.get(coin.lower(), coin.lower())
            print(f"\nProcessing {coin} ({coin_id})...")
            
            # Use CoinGecko API to get historical prices
            url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart/range"
            params = {
                'vs_currency': 'gbp',
                'from': int(start_date.timestamp()),
                'to': int(end_date.timestamp())
            }
            
            response = requests.get(url, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                if 'prices' in data:
                    prices_fetched = 0
                    prices_stored = 0
                    
                    for timestamp_ms, price in data['prices']:
                        # Convert timestamp to date
                        date_obj = datetime.fromtimestamp(timestamp_ms / 1000).date()
                        
                        # Only store if within our date range
                        if start_date <= date_obj <= end_date:
                            prices_fetched += 1
                            
                            # Check if price already exists
                            existing_price = HistoricalPrice.query.filter_by(
                                date=date_obj, 
                                coin=coin.lower()
                            ).first()
                            
                            if not existing_price:
                                # Store new price
                                historical_price = HistoricalPrice(
                                    date=date_obj,
                                    coin=coin.lower(),
                                    gbp_price=price
                                )
                                db.session.add(historical_price)
                                prices_stored += 1
                    
                    # Commit batch for this coin
                    try:
                        db.session.commit()
                        print(f"✓ {coin}: Fetched {prices_fetched} prices, stored {prices_stored} new prices")
                        total_prices_fetched += prices_fetched
                        total_prices_stored += prices_stored
                    except Exception as e:
                        db.session.rollback()
                        print(f"✗ Error storing prices for {coin}: {e}")
                else:
                    print(f"✗ No price data for {coin}")
            else:
                print(f"✗ API error for {coin}: {response.status_code}")
            
            # Rate limiting - be nice to the API
            time.sleep(1)
        
        return {
            'success': True,
            'total_prices_fetched': total_prices_fetched,
            'total_prices_stored': total_prices_stored,
            'coins_processed': len(coins)
        }
        
    except Exception as e:
        print(f"Error fetching historical prices: {e}")
        return {
            'success': False,
            'error': str(e)
        }

def import_bitrue_data():
    """Import Bitrue CSV files"""
    bitrue_files = glob.glob('imports/bitrue/*.csv')
    transactions = []
    
    # Collect all transactions first
    all_transactions = []
    for file_path in bitrue_files:
        try:
            df = pd.read_csv(file_path)
            for _, row in df.iterrows():
                # Parse date
                date_obj = parser.parse(row['Date(UTC)'])
                
                # Create transaction
                transaction = Transaction(
                    date=date_obj.date(),
                    source='bitrue',
                    operation=row['Operation'],
                    coin=row['Coin'].lower(),
                    amount=float(row['Change']),
                    tax_year=get_uk_tax_year(date_obj.date())
                )
                
                all_transactions.append(transaction)
                
        except Exception as e:
            print(f"Error processing {file_path}: {e}")
    
    # Get unique coins for batch pricing
    unique_coins = list(set([t.coin for t in all_transactions]))
    print(f"Found {len(unique_coins)} unique coins: {unique_coins}")
    
    # Apply prices to transactions (try historical first, then current as fallback)
    for transaction in all_transactions:
        # Try to get historical price for the transaction date
        historical_price = get_gbp_price_for_date(transaction.coin, transaction.date)
        
        if historical_price:
            transaction.gbp_price = historical_price
            transaction.gbp_amount = transaction.amount * historical_price
            print(f"✓ Set HISTORICAL GBP price for {transaction.coin} on {transaction.date}: £{historical_price} -> £{transaction.gbp_amount}")
        else:
            # Fallback to current price
            current_price = get_current_gbp_price(transaction.coin)
            if current_price:
                transaction.gbp_price = current_price
                transaction.gbp_amount = transaction.amount * current_price
                print(f"⚠ Set CURRENT GBP price for {transaction.coin} on {transaction.date}: £{current_price} -> £{transaction.gbp_amount}")
            else:
                print(f"✗ No GBP price available for {transaction.coin} on {transaction.date}")
    
    return all_transactions

def import_cryptocom_data():
    """Import Crypto.com CSV files"""
    cryptocom_files = glob.glob('imports/crypto.com/*.csv')
    transactions = []
    
    for file_path in cryptocom_files:
        try:
            df = pd.read_csv(file_path)
            for _, row in df.iterrows():
                # Parse timestamp
                date_obj = parser.parse(row['Timestamp (UTC)'])
                
                # Create transaction
                transaction = Transaction(
                    date=date_obj.date(),
                    source='crypto.com',
                    operation=row['Transaction Description'],
                    coin=row['Currency'].lower(),
                    amount=float(row['Amount']),
                    gbp_amount=float(row['Native Amount']) if pd.notna(row['Native Amount']) else None,
                    gbp_price=float(row['Native Amount']) / float(row['Amount']) if pd.notna(row['Native Amount']) and float(row['Amount']) != 0 else None,
                    tax_year=get_uk_tax_year(date_obj.date())
                )
                
                transactions.append(transaction)
                
        except Exception as e:
            print(f"Error processing {file_path}: {e}")
    
    return transactions

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/import-data', methods=['POST'])
def import_data():
    """Import all CSV data from imports folder"""
    try:
        # Clear existing data
        Transaction.query.delete()
        db.session.commit()
        
        # Import new data
        bitrue_transactions = import_bitrue_data()
        cryptocom_transactions = import_cryptocom_data()
        
        # Add to database
        all_transactions = bitrue_transactions + cryptocom_transactions
        db.session.add_all(all_transactions)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Successfully imported {len(all_transactions)} transactions',
            'bitrue_count': len(bitrue_transactions),
            'cryptocom_count': len(cryptocom_transactions)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error importing data: {str(e)}'
        }), 500

@app.route('/api/transactions')
def get_transactions():
    """Get all transactions with optional filtering"""
    tax_year = request.args.get('tax_year', type=int)
    source = request.args.get('source')
    coin = request.args.get('coin')
    
    query = Transaction.query
    
    if tax_year:
        query = query.filter(Transaction.tax_year == tax_year)
    if source:
        query = query.filter(Transaction.source == source)
    if coin:
        query = query.filter(Transaction.coin == coin.lower())
    
    transactions = query.order_by(Transaction.date.asc()).all()  # Order by date ascending for proper balance calculation
    return jsonify(calculate_balances(transactions))

@app.route('/api/summary')
def get_summary():
    """Get tax summary by year"""
    tax_year = request.args.get('tax_year', type=int)
    
    if tax_year:
        transactions = Transaction.query.filter(Transaction.tax_year == tax_year).all()
    else:
        transactions = Transaction.query.all()
    
    # Group by coin
    coin_summary = {}
    total_gbp = 0
    
    for t in transactions:
        if t.coin not in coin_summary:
            coin_summary[t.coin] = {
                'total_amount': 0,
                'total_gbp': 0,
                'transactions': 0
            }
        
        coin_summary[t.coin]['total_amount'] += t.amount
        if t.gbp_amount:
            coin_summary[t.coin]['total_gbp'] += t.gbp_amount
            total_gbp += t.gbp_amount
        coin_summary[t.coin]['transactions'] += 1
    
    return jsonify({
        'coin_summary': coin_summary,
        'total_gbp': total_gbp,
        'total_transactions': len(transactions),
        'tax_year': tax_year
    })

@app.route('/api/tax-years')
def get_tax_years():
    """Get available tax years"""
    years = db.session.query(Transaction.tax_year).distinct().all()
    return jsonify([year[0] for year in years])

@app.route('/api/coins')
def get_coins():
    """Get available coins"""
    coins = db.session.query(Transaction.coin).distinct().all()
    return jsonify([coin[0] for coin in coins])

@app.route('/api/balances')
def get_balances():
    """Get current balances by coin"""
    tax_year = request.args.get('tax_year', type=int)
    
    query = Transaction.query
    
    if tax_year:
        query = query.filter(Transaction.tax_year == tax_year)
    
    transactions = query.order_by(Transaction.date.asc()).all()
    balances = calculate_balances(transactions)
    
    # Get final balances for each coin
    coin_balances = {}
    for balance in balances:
        coin = balance['coin']
        if coin not in coin_balances:
            coin_balances[coin] = {
                'coin_balance': 0,
                'gbp_balance': 0,
                'transactions': 0
            }
        coin_balances[coin]['coin_balance'] = balance['coin_balance']
        coin_balances[coin]['gbp_balance'] = balance['gbp_balance']
        coin_balances[coin]['transactions'] += 1
    
    return jsonify(coin_balances)

@app.route('/api/selected-transactions', methods=['POST'])
def get_selected_transactions():
    """Get transactions by IDs for selection"""
    try:
        data = request.get_json()
        transaction_ids = data.get('transaction_ids', [])
        
        if not transaction_ids:
            return jsonify([])
        
        transactions = Transaction.query.filter(Transaction.id.in_(transaction_ids)).order_by(Transaction.date.asc()).all()
        return jsonify(calculate_balances(transactions))
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error getting selected transactions: {str(e)}'
        }), 500

@app.route('/api/refresh-prices', methods=['POST'])
def refresh_prices():
    """Refresh GBP prices for transactions missing prices"""
    try:
        transactions = Transaction.query.filter(Transaction.gbp_price.is_(None)).all()
        
        if not transactions:
            return jsonify({
                'success': True,
                'message': 'No transactions need price updates',
                'updated_count': 0
            })
        
        print(f"Refreshing prices for {len(transactions)} transactions")
        
        # Apply historical prices to transactions
        updated_count = 0
        for transaction in transactions:
            # Try to get historical price for the transaction date
            historical_price = get_gbp_price_for_date(transaction.coin, transaction.date)
            
            if historical_price:
                transaction.gbp_price = historical_price
                transaction.gbp_amount = transaction.amount * historical_price
                updated_count += 1
                print(f"✓ Set HISTORICAL price for {transaction.coin} on {transaction.date}: £{historical_price}")
            else:
                # Fallback to current price
                current_price = get_current_gbp_price(transaction.coin)
                if current_price:
                    transaction.gbp_price = current_price
                    transaction.gbp_amount = transaction.amount * current_price
                    updated_count += 1
                    print(f"⚠ Set CURRENT price for {transaction.coin} on {transaction.date}: £{current_price}")
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Updated GBP prices for {updated_count} transactions',
            'updated_count': updated_count
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error refreshing prices: {str(e)}'
        }), 500

@app.route('/api/refresh-all-prices', methods=['POST'])
def refresh_all_prices():
    """Refresh GBP prices for ALL transactions (overwrite existing prices)"""
    try:
        transactions = Transaction.query.all()
        
        if not transactions:
            return jsonify({
                'success': True,
                'message': 'No transactions found',
                'updated_count': 0
            })
        
        print(f"Refreshing ALL prices for {len(transactions)} transactions")
        
        # Apply historical prices to ALL transactions
        updated_count = 0
        for transaction in transactions:
            # Try to get historical price for the transaction date
            historical_price = get_gbp_price_for_date(transaction.coin, transaction.date)
            
            if historical_price:
                transaction.gbp_price = historical_price
                transaction.gbp_amount = transaction.amount * historical_price
                updated_count += 1
                print(f"✓ Set HISTORICAL price for {transaction.coin} on {transaction.date}: £{historical_price}")
            else:
                # Fallback to current price
                current_price = get_current_gbp_price(transaction.coin)
                if current_price:
                    transaction.gbp_price = current_price
                    transaction.gbp_amount = transaction.amount * current_price
                    updated_count += 1
                    print(f"⚠ Set CURRENT price for {transaction.coin} on {transaction.date}: £{current_price}")
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Updated GBP prices for {updated_count} transactions',
            'updated_count': updated_count
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error refreshing all prices: {str(e)}'
        }), 500

@app.route('/api/fetch-historical-prices', methods=['POST'])
def fetch_historical_prices():
    """Fetch and store historical prices for all coins from transactions"""
    try:
        # Get all unique coins from transactions
        coins = get_all_unique_coins()
        
        if not coins:
            return jsonify({
                'success': False,
                'message': 'No coins found in transactions. Please import data first.'
            }), 400
        
        print(f"Found {len(coins)} unique coins: {coins}")
        
        # Fetch historical prices
        result = fetch_historical_prices_for_coins(coins, days_back=90)
        
        if result['success']:
            return jsonify({
                'success': True,
                'message': f"Successfully fetched historical prices for {result['coins_processed']} coins",
                'total_prices_fetched': result['total_prices_fetched'],
                'total_prices_stored': result['total_prices_stored'],
                'coins_processed': result['coins_processed']
            })
        else:
            return jsonify({
                'success': False,
                'message': f"Error fetching historical prices: {result.get('error', 'Unknown error')}"
            }), 500
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error fetching historical prices: {str(e)}'
        }), 500

@app.route('/api/historical-prices')
def get_historical_prices():
    """Get stored historical prices with optional filtering"""
    try:
        coin = request.args.get('coin')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        
        query = HistoricalPrice.query
        
        if coin:
            query = query.filter(HistoricalPrice.coin == coin.lower())
        if start_date:
            query = query.filter(HistoricalPrice.date >= start_date)
        if end_date:
            query = query.filter(HistoricalPrice.date <= end_date)
        
        prices = query.order_by(HistoricalPrice.date.desc()).all()
        
        return jsonify({
            'success': True,
            'prices': [price.to_dict() for price in prices],
            'count': len(prices)
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error getting historical prices: {str(e)}'
        }), 500

@app.route('/api/historical-prices/stats')
def get_historical_prices_stats():
    """Get statistics about stored historical prices"""
    try:
        # Get total count
        total_prices = HistoricalPrice.query.count()
        
        # Get unique coins
        unique_coins = db.session.query(HistoricalPrice.coin).distinct().all()
        unique_coins = [coin[0] for coin in unique_coins]
        
        # Get date range
        min_date = db.session.query(db.func.min(HistoricalPrice.date)).scalar()
        max_date = db.session.query(db.func.max(HistoricalPrice.date)).scalar()
        
        # Get prices per coin
        prices_per_coin = {}
        for coin in unique_coins:
            count = HistoricalPrice.query.filter_by(coin=coin).count()
            prices_per_coin[coin] = count
        
        return jsonify({
            'success': True,
            'total_prices': total_prices,
            'unique_coins': unique_coins,
            'date_range': {
                'min_date': min_date.strftime('%Y-%m-%d') if min_date else None,
                'max_date': max_date.strftime('%Y-%m-%d') if max_date else None
            },
            'prices_per_coin': prices_per_coin
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error getting historical prices stats: {str(e)}'
        }), 500

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000) 