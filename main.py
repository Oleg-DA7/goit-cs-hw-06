import mimetypes
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from datetime import datetime
from threading import Thread
import socket
from urllib.parse import unquote_plus, quote_plus 
from pymongo import MongoClient
from dotenv import load_dotenv
import os
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s') 

load_dotenv(dotenv_path='app.env')

MONGO_USER = os.getenv('MONGO_INITDB_ROOT_USERNAME')
MONGO_PASSWORD = os.getenv('MONGO_INITDB_ROOT_PASSWORD')

try:
    encoded_user = quote_plus(MONGO_USER)
    encoded_password = quote_plus(MONGO_PASSWORD)
    client = MongoClient(f"mongodb://{encoded_user}:{encoded_password}@mongo:27017/")
    db = client.my_database
    collection = db.messages
    client.admin.command('ping') 
    logging.info("Успішне підключення до MongoDB.")
except Exception as e:
    logging.error(f"Помилка підключення до MongoDB: {e}")
    exit(1)

def run_socket_server():

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:

        s.bind(('localhost', 5000))
        logging.info("Socket-сервер запущений і слухає порт 5000...")

        while True:
            try:
                data, addr = s.recvfrom(1024)
                logging.info(f"Socket-сервер отримав байти: {data} від {addr}")
                data_str = data.decode('utf-8')
                logging.info(f"Socket-сервер декодував рядок: {data_str}")

                data_dict = {key: unquote_plus(value) for key, value in (pair.split('=') for pair in data_str.split('&'))}
                data_dict['date'] = str(datetime.now())

                logging.info(f"Socket-сервер готовий вставити в БД: {data_dict}")
                collection.insert_one(data_dict)
                logging.info(f"Збережено в БД: {data_dict}")
            except Exception as e:
                logging.error(f"Помилка обробки або збереження в БД (Socket-сервер): {e}")


class HttpHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        pr_url = urllib.parse.urlparse(self.path)
        if pr_url.path == '/':
            self.send_static_file('/static/index.html')
        elif pr_url.path == '/message.html':
            self.send_static_file('/static/message.html')
        elif pr_url.path.startswith('/static/'):
            self.send_static_file(pr_url.path)
        else:
            self.send_static_file('/static/error.html', 404)

    def do_POST(self):
        logging.info("HTTP-сервер отримав POST-запит.")
        try:
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length)
            logging.info(f"Отримані POST-дані (байти): {post_data}")

            self.send_data_to_socket_server(post_data)
            logging.info("POST-дані відправлені на Socket-сервер.")

            self.send_response(302)
            self.send_header('Location', '/')
            self.end_headers()
        except Exception as e:
            logging.error(f"Помилка обробки POST-запиту в HTTP-сервері: {e}")
            self.send_error(500, "Internal Server Error")


    def send_data_to_socket_server(self, data):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.sendto(data, ('localhost', 5000))

    def send_static_file(self, path, status=200): 
        try:
            self.send_response(status)
            mime_type, _ = mimetypes.guess_type(path)
            self.send_header('Content-type', mime_type if mime_type else 'application/octet-stream')
            self.end_headers()
            with open(f'.{path}', 'rb') as file:
                self.wfile.write(file.read())
        except FileNotFoundError:
            logging.error(f"Статичний файл не знайдено: {path}")
            self.send_error(404, f"Static file not found: {path}")
        except Exception as e:
            logging.error(f"Помилка при відправці статичного файлу {path}: {e}")
            self.send_error(500, "Internal Server Error")


def run_http_server():
    server_address = ('', 3000)
    httpd = HTTPServer(server_address, HttpHandler)
    logging.info("HTTP-сервер запущен на порту 3000...")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        logging.info("HTTP-сервер остановлен (KeyboardInterrupt).")
        httpd.server_close()
    except Exception as e:
        logging.error(f"Ошибка HTTP-сервера: {e}")


if __name__ == '__main__':
    socket_thread = Thread(target=run_socket_server, daemon=True)
    socket_thread.start()

    run_http_server()

