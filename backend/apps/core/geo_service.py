"""
Geolocation and IP intelligence service.
Provides country lookup and VPN/proxy detection for moderation.
"""

import logging
import hashlib
from typing import Optional, Dict, Any
from django.core.cache import cache

logger = logging.getLogger(__name__)


class GeoLocationService:
    """
    Service for IP geolocation and VPN detection.
    Uses geoip2 for country lookup and heuristic VPN detection.
    """
    
    def __init__(self):
        self.geoip_reader = None
        self._init_geoip()
    
    def _init_geoip(self):
        """Initialize GeoIP2 reader."""
        try:
            import geoip2.database
            import geoip2.errors
            from django.conf import settings
            import os
            
            # Try to load GeoLite2 database
            db_path = getattr(settings, 'GEOIP_PATH', None)
            if db_path and os.path.exists(db_path):
                self.geoip_reader = geoip2.database.Reader(db_path)
                logger.info("GeoIP2 database loaded successfully")
            else:
                logger.warning("GeoIP2 database not found. Using fallback methods.")
        except ImportError:
            logger.warning("geoip2 not installed. Install with: pip install geoip2 maxminddb-geolite2")
        except Exception as e:
            logger.error(f"Failed to initialize GeoIP2: {e}")
    
    def get_client_ip(self, request) -> str:
        """
        Extract real client IP from request headers.
        Handles X-Forwarded-For, Cloudflare, and other proxies.
        
        Args:
            request: Django request object
            
        Returns:
            str: Client IP address
        """
        # Try X-Forwarded-For first (standard proxy header)
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            # Take the first IP in the chain (original client)
            ip = x_forwarded_for.split(',')[0].strip()
            return ip
        
        # Try Cloudflare's CF-Connecting-IP
        cf_ip = request.META.get('HTTP_CF_CONNECTING_IP')
        if cf_ip:
            return cf_ip.strip()
        
        # Try X-Real-IP (nginx proxy)
        real_ip = request.META.get('HTTP_X_REAL_IP')
        if real_ip:
            return real_ip.strip()
        
        # Fall back to REMOTE_ADDR
        return request.META.get('REMOTE_ADDR', '0.0.0.0')
    
    def get_country_from_ip(self, ip: str) -> str:
        """
        Get country code from IP address.
        
        Args:
            ip: IP address
            
        Returns:
            str: Two-letter country code (ISO 3166-1 alpha-2) or empty string
        """
        # Check cache first
        cache_key = f"geo_country_{ip}"
        cached_country = cache.get(cache_key)
        if cached_country is not None:
            return cached_country
        
        country_code = ""
        
        # Try GeoIP2 if available
        if self.geoip_reader:
            try:
                response = self.geoip_reader.country(ip)
                country_code = response.country.iso_code or ""
                
                # Cache for 24 hours
                cache.set(cache_key, country_code, 86400)
                return country_code
            except Exception as e:
                logger.debug(f"GeoIP lookup failed for {ip}: {e}")
        
        # Fallback: Use free ip-api.com (rate limited to 45 req/min)
        try:
            import requests
            response = requests.get(
                f"http://ip-api.com/json/{ip}",
                params={'fields': 'countryCode'},
                timeout=2
            )
            
            if response.status_code == 200:
                data = response.json()
                country_code = data.get('countryCode', '')
                
                # Cache for 24 hours
                cache.set(cache_key, country_code, 86400)
        except Exception as e:
            logger.warning(f"Fallback IP lookup failed for {ip}: {e}")
        
        return country_code
    
    def is_vpn_or_proxy(self, ip: str) -> bool:
        """
        Detect if IP is from VPN/proxy.
        Uses heuristic checks and known VPN IP ranges.
        
        Note: This is NOT 100% accurate. It's a best-effort heuristic.
        
        Args:
            ip: IP address
            
        Returns:
            bool: True if VPN/proxy is suspected, False otherwise
        """
        # Check cache first
        cache_key = f"vpn_check_{ip}"
        cached_result = cache.get(cache_key)
        if cached_result is not None:
            return cached_result
        
        is_vpn = False
        
        # Skip private IPs
        if self._is_private_ip(ip):
            cache.set(cache_key, False, 3600)
            return False
        
        # Method 1: Check against known VPN/proxy providers
        # This would require a database of VPN IPs (not included here)
        # For production, consider services like:
        # - ipapi.co/api (includes VPN detection)
        # - proxycheck.io
        # - vpnapi.io
        
        # Method 2: Use ip-api.com which has basic proxy detection
        try:
            import requests
            response = requests.get(
                f"http://ip-api.com/json/{ip}",
                params={'fields': 'proxy'},
                timeout=2
            )
            
            if response.status_code == 200:
                data = response.json()
                is_vpn = data.get('proxy', False)
                
                # Cache for 6 hours
                cache.set(cache_key, is_vpn, 21600)
                return is_vpn
        except Exception as e:
            logger.warning(f"VPN check failed for {ip}: {e}")
        
        # Cache negative result for 1 hour
        cache.set(cache_key, is_vpn, 3600)
        return is_vpn
    
    def _is_private_ip(self, ip: str) -> bool:
        """Check if IP is private/local."""
        try:
            import ipaddress
            ip_obj = ipaddress.ip_address(ip)
            return ip_obj.is_private or ip_obj.is_loopback
        except ValueError:
            return False
    
    def hash_ip(self, ip: str) -> str:
        """
        Create a hash of IP for privacy-preserving storage.
        Useful when you want to track without storing raw IPs.
        
        Args:
            ip: IP address
            
        Returns:
            str: SHA256 hash of IP
        """
        return hashlib.sha256(ip.encode()).hexdigest()
    
    def get_full_context(self, ip: str) -> Dict[str, Any]:
        """
        Get comprehensive IP intelligence.
        
        Args:
            ip: IP address
            
        Returns:
            dict: Context including country, VPN status, etc.
        """
        return {
            'ip': ip,
            'ip_hash': self.hash_ip(ip),
            'country_code': self.get_country_from_ip(ip),
            'vpn_detected': self.is_vpn_or_proxy(ip),
            'is_private': self._is_private_ip(ip)
        }
