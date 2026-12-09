"""Asynchronous, HTTPS-only Open-Meteo requests through Qt's network stack."""
import json
from urllib.parse import urlencode
from PySide6.QtCore import QObject, Signal, QUrl
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest, QNetworkReply


class WeatherClient(QObject):
    locations = Signal(list)
    forecast = Signal(dict)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.network = QNetworkAccessManager(self)
        self.active = {}

    def request(self, kind, host, path, params):
        old = self.active.pop(kind, None)
        if old:
            old.abort()
        request = QNetworkRequest(QUrl("https://" + host + path + "?" + urlencode(params)))
        request.setTransferTimeout(15000)
        request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, "BirthdayCat/1.0 (personal desktop companion)")
        reply = self.network.get(request)
        self.active[kind] = reply
        reply.finished.connect(lambda: self.finished(kind, reply))

    def search(self, name):
        self.request("locations", "geocoding-api.open-meteo.com", "/v1/search",
                     {"name": name, "count": 8, "language": "zh", "format": "json"})

    def fetch(self, place):
        self.request("forecast", "api.open-meteo.com", "/v1/forecast",
                     {"latitude": place["latitude"], "longitude": place["longitude"],
                      "current": "temperature_2m,weather_code,precipitation",
                      "daily": "temperature_2m_max,temperature_2m_min,weather_code",
                      "timezone": "auto", "forecast_days": 1})

    def finished(self, kind, reply):
        if self.active.get(kind) is not reply:
            reply.deleteLater()
            return
        self.active.pop(kind, None)
        try:
            if reply.error() != QNetworkReply.NetworkError.NoError:
                raise ValueError("暂时连不上天气服务，请检查网络后重试。")
            data = json.loads(bytes(reply.readAll()))
            if data.get("error"):
                raise ValueError("天气服务暂时不可用，请稍后再试。")
            if kind == "locations":
                self.locations.emit(data.get("results", []))
            else:
                if not isinstance(data.get("current", {}).get("temperature_2m"), (int, float)):
                    raise ValueError("暂时没有这个城市的天气数据。")
                self.forecast.emit(data)
        except (ValueError, KeyError, TypeError) as exc:
            self.failed.emit(str(exc))
        finally:
            reply.deleteLater()
