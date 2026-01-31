"""
Descargador de datos OHLCV usando ccxt.
"""

import ccxt
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, Union
import time


class OHLCVDownloader:
    """
    Descarga datos OHLCV de múltiples exchanges usando ccxt.

    Attributes:
        exchange: Instancia del exchange ccxt
        exchange_name: Nombre del exchange

    Example:
        >>> downloader = OHLCVDownloader('binance')
        >>> df = downloader.download('BTC/USDT', '15m', '2020-01-01', '2024-01-01')
        >>> downloader.save(df, 'candlesticks/BTC_USDT_15m.csv')
    """

    # Exchanges soportados y sus límites
    EXCHANGE_LIMITS = {
        'binance': 1000,
        'kraken': 720,
        'coinbase': 300,
        'kucoin': 1500,
        'bybit': 200,
        'okx': 100,
    }

    def __init__(self, exchange: str = 'binance'):
        """
        Inicializa el downloader.

        Args:
            exchange: Nombre del exchange (binance, kraken, etc.)
        """
        self.exchange_name = exchange.lower()

        if not hasattr(ccxt, self.exchange_name):
            raise ValueError(f"Exchange no soportado: {exchange}")

        exchange_class = getattr(ccxt, self.exchange_name)
        self.exchange = exchange_class({
            'enableRateLimit': True,
            'timeout': 30000,
        })

        self.limit = self.EXCHANGE_LIMITS.get(self.exchange_name, 500)

    def download(
        self,
        symbol: str,
        timeframe: str,
        start_date: Union[str, datetime],
        end_date: Optional[Union[str, datetime]] = None,
        progress: bool = True
    ) -> pd.DataFrame:
        """
        Descarga datos OHLCV con paginación automática.

        Args:
            symbol: Par de trading (ej: 'BTC/USDT')
            timeframe: Timeframe (ej: '1m', '5m', '15m', '1h', '1d')
            start_date: Fecha de inicio (str 'YYYY-MM-DD' o datetime)
            end_date: Fecha de fin (None = hasta ahora)
            progress: Mostrar progreso de descarga

        Returns:
            DataFrame con columnas: timestamp, open, high, low, close, volume
        """
        # Parsear fechas
        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, '%Y-%m-%d')
        if isinstance(end_date, str):
            end_date = datetime.strptime(end_date, '%Y-%m-%d')
        if end_date is None:
            end_date = datetime.now(timezone.utc)

        # Asegurar timezone UTC
        if start_date.tzinfo is None:
            start_date = start_date.replace(tzinfo=timezone.utc)
        if end_date.tzinfo is None:
            end_date = end_date.replace(tzinfo=timezone.utc)

        # Convertir a timestamp en ms
        since = int(start_date.timestamp() * 1000)
        until = int(end_date.timestamp() * 1000)

        # Calcular intervalo en ms
        timeframe_ms = self._timeframe_to_ms(timeframe)

        all_candles = []
        current_since = since

        if progress:
            total_expected = (until - since) // timeframe_ms
            print(f"Descargando {symbol} {timeframe} desde {start_date.date()} hasta {end_date.date()}")
            print(f"Esperado: ~{total_expected:,} velas")

        while current_since < until:
            try:
                candles = self.exchange.fetch_ohlcv(
                    symbol,
                    timeframe,
                    since=current_since,
                    limit=self.limit
                )

                if not candles:
                    break

                all_candles.extend(candles)

                # Actualizar posición
                last_timestamp = candles[-1][0]
                if last_timestamp <= current_since:
                    break
                current_since = last_timestamp + timeframe_ms

                if progress and len(all_candles) % 10000 == 0:
                    print(f"  Descargadas: {len(all_candles):,} velas")

                # Pequeña pausa para respetar rate limits
                time.sleep(self.exchange.rateLimit / 1000)

            except ccxt.RateLimitExceeded:
                print("Rate limit alcanzado, esperando 60s...")
                time.sleep(60)
            except ccxt.NetworkError as e:
                print(f"Error de red: {e}, reintentando...")
                time.sleep(5)

        if not all_candles:
            return pd.DataFrame(columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])

        # Crear DataFrame
        df = pd.DataFrame(
            all_candles,
            columns=['timestamp', 'open', 'high', 'low', 'close', 'volume']
        )

        # Convertir timestamp a datetime
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms', utc=True)

        # Eliminar duplicados y ordenar
        df.drop_duplicates(subset=['timestamp'], keep='first', inplace=True)
        df.sort_values('timestamp', inplace=True)
        df.reset_index(drop=True, inplace=True)

        # Filtrar rango exacto
        df = df[(df['timestamp'] >= start_date) & (df['timestamp'] <= end_date)]

        if progress:
            print(f"Descarga completa: {len(df):,} velas")

        return df

    def download_incremental(
        self,
        filepath: Union[str, Path],
        symbol: str,
        timeframe: str
    ) -> pd.DataFrame:
        """
        Actualiza un archivo CSV existente con datos nuevos.

        Args:
            filepath: Ruta al archivo CSV existente
            symbol: Par de trading
            timeframe: Timeframe

        Returns:
            DataFrame actualizado
        """
        filepath = Path(filepath)

        if not filepath.exists():
            raise FileNotFoundError(f"Archivo no encontrado: {filepath}")

        # Cargar datos existentes
        df_existing = pd.read_csv(filepath, parse_dates=['timestamp'])

        # Última fecha en el archivo
        last_date = df_existing['timestamp'].max()

        # Descargar nuevos datos
        df_new = self.download(
            symbol,
            timeframe,
            start_date=last_date,
            end_date=None,
            progress=True
        )

        if df_new.empty:
            print("No hay datos nuevos")
            return df_existing

        # Combinar y eliminar duplicados
        df_combined = pd.concat([df_existing, df_new], ignore_index=True)
        df_combined.drop_duplicates(subset=['timestamp'], keep='last', inplace=True)
        df_combined.sort_values('timestamp', inplace=True)
        df_combined.reset_index(drop=True, inplace=True)

        # Guardar actualizado
        df_combined.to_csv(filepath, index=False)
        print(f"Archivo actualizado: {len(df_combined) - len(df_existing)} velas nuevas")

        return df_combined

    def save(
        self,
        df: pd.DataFrame,
        filepath: Union[str, Path],
        index: bool = False
    ) -> None:
        """
        Guarda DataFrame a CSV.

        Args:
            df: DataFrame a guardar
            filepath: Ruta de destino
            index: Si incluir índice
        """
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(filepath, index=index)
        print(f"Guardado: {filepath} ({len(df):,} filas)")

    def get_available_symbols(self) -> list:
        """Retorna lista de símbolos disponibles en el exchange."""
        self.exchange.load_markets()
        return list(self.exchange.symbols)

    def get_available_timeframes(self) -> list:
        """Retorna lista de timeframes soportados."""
        return list(self.exchange.timeframes.keys())

    def _timeframe_to_ms(self, timeframe: str) -> int:
        """Convierte timeframe string a milisegundos."""
        multipliers = {
            'm': 60 * 1000,
            'h': 60 * 60 * 1000,
            'd': 24 * 60 * 60 * 1000,
            'w': 7 * 24 * 60 * 60 * 1000,
        }

        unit = timeframe[-1]
        value = int(timeframe[:-1])

        if unit not in multipliers:
            raise ValueError(f"Timeframe no válido: {timeframe}")

        return value * multipliers[unit]
