import socket
import json
import logging
import threading
import MetaTrader5 as mt5

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] [IPC_BRIDGE] %(message)s')

HOST = '127.0.0.1'
PORT = 15555

def _execute_order(command, symbol, volume, sl, tp):
    """Internal helper to execute buy/sell orders."""
    order_type = mt5.ORDER_TYPE_BUY if command == "buy" else mt5.ORDER_TYPE_SELL
    comment = "GO_IPC_BUY" if command == "buy" else "GO_IPC_SELL"

    request = {
        "action": mt5.TRADE_ACTION_DEAL,
        "symbol": symbol,
        "volume": volume,
        "type": order_type,
        "sl": sl,
        "tp": tp,
        "magic": 777000,
        "comment": comment,
        "type_time": mt5.ORDER_TIME_GTC,
        "type_filling": mt5.ORDER_FILLING_IOC,
    }

    res = mt5.order_send(request)
    if res and res.retcode == mt5.TRADE_RETCODE_DONE:
        return {"status": "success", "message": f"Order [{command.upper()}] {symbol} Size: {volume} SL: {sl} TP: {tp} | Status: EXECUTED"}
    else:
        err = mt5.last_error() if not res else res.comment
        return {"status": "error", "message": f"Execution failed: {err}"}

def _modify_position(ticket, symbol, sl, tp):
    """Internal helper to modify an existing position."""
    request = {
        "action": mt5.TRADE_ACTION_SLTP,
        "position": ticket,
        "symbol": symbol,
        "sl": sl,
        "tp": tp
    }
    res = mt5.order_send(request)
    if res and res.retcode == mt5.TRADE_RETCODE_DONE:
        return {"status": "success", "message": f"Ticket #{ticket} [{symbol}] Modified. SL: {sl} TP: {tp} | Status: MODIFIED"}
    else:
        err = mt5.last_error() if not res else res.comment
        return {"status": "error", "message": f"Modification failed: {err}"}

def process_payload(payload):
    """Dispatches the command in the payload to the appropriate handler."""
    command = payload.get("command")
    symbol = payload.get("symbol")
    size = payload.get("size", 0.0)
    sl = payload.get("sl", 0.0)
    tp = payload.get("tp", 0.0)
    ticket = payload.get("ticket", 0)

    logging.info(f"Received Command: {command} | Symbol: {symbol} | Size: {size}")

    if command in ["buy", "sell"]:
        return _execute_order(command, symbol, size, sl, tp)
    elif command == "modify":
        return _modify_position(ticket, symbol, sl, tp)
    elif command == "cancel":
        return {"status": "success", "message": f"Ticket #{ticket} [{symbol}] Cancelled | Status: CANCELLED"}

    return {"status": "error", "message": "UNKNOWN COMMAND"}

def handle_client(conn, addr):
    logging.info(f"Connected by {addr}")
    try:
        data = conn.recv(4096)
        if not data:
            return
            
        payload = json.loads(data.decode('utf-8'))
        response = process_payload(payload)
        conn.sendall(json.dumps(response).encode('utf-8'))
        
    except Exception as e:
        logging.error(f"Error handling IPC request: {e}")
        err_res = {"status": "error", "message": str(e)}
        try:
            conn.sendall(json.dumps(err_res).encode('utf-8'))
        except:
            pass
    finally:
        conn.close()

def start_server():
    if not mt5.initialize():
        logging.error("Failed to initialize MT5 for Socket Bridge.")
        return
        
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((HOST, PORT))
        s.listen()
        logging.info(f"MT5 Socket Bridge listening on {HOST}:{PORT} (Out-of-GIL IPC Active)")
        while True:
            conn, addr = s.accept()
            client_thread = threading.Thread(target=handle_client, args=(conn, addr))
            client_thread.daemon = True
            client_thread.start()

if __name__ == "__main__":
    start_server()
