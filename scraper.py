from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import TimeoutException, NoSuchElementException
import requests
import pickle
import os
import time
import logging
import re
from urllib.parse import quote_plus

logger = logging.getLogger(__name__)

class AutoValueScraper:
    def __init__(self):
        self.cookies_file = 'facebook_cookies.pkl'
        self.driver = None
    
    def _get_driver(self):
        """Crear instancia de Chrome con Selenium"""
        if self.driver:
            return self.driver
            
        chrome_options = Options()
        chrome_options.add_argument('--headless')
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1920,1080')
        chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
        
        try:
            self.driver = webdriver.Chrome(options=chrome_options)
            return self.driver
        except Exception as e:
            logger.error(f"Error creando driver: {e}")
            return None
    
    def _close_driver(self):
        """Cerrar driver"""
        if self.driver:
            try:
                self.driver.quit()
                self.driver = None
            except:
                pass
    
    # ============================================
    # FACEBOOK LOGIN Y COOKIES
    # ============================================
    
    def login_facebook(self, email, password):
        """
        Login manual en Facebook y guardar cookies
        """
        logger.info("Iniciando login en Facebook...")
        
        driver = self._get_driver()
        if not driver:
            return False
        
        try:
            driver.get('https://www.facebook.com')
            time.sleep(2)
            
            # Ingresar email
            email_input = WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.ID, 'email'))
            )
            email_input.send_keys(email)
            
            # Ingresar password
            pass_input = driver.find_element(By.ID, 'pass')
            pass_input.send_keys(password)
            
            # Click login
            login_btn = driver.find_element(By.NAME, 'login')
            login_btn.click()
            
            # Esperar que cargue
            time.sleep(5)
            
            # Verificar si el login fue exitoso
            if 'login' in driver.current_url.lower():
                logger.error("Login falló - aún en página de login")
                return False
            
            # Guardar cookies
            cookies = driver.get_cookies()
            with open(self.cookies_file, 'wb') as f:
                pickle.dump(cookies, f)
            
            logger.info("✅ Login exitoso, cookies guardadas")
            return True
            
        except Exception as e:
            logger.error(f"Error en login Facebook: {e}")
            return False
    
    def _load_facebook_cookies(self, driver):
        """Cargar cookies guardadas de Facebook"""
        if not os.path.exists(self.cookies_file):
            return False
        
        try:
            driver.get('https://www.facebook.com')
            time.sleep(1)
            
            with open(self.cookies_file, 'rb') as f:
                cookies = pickle.load(f)
            
            for cookie in cookies:
                driver.add_cookie(cookie)
            
            driver.refresh()
            time.sleep(2)
            
            return True
        except Exception as e:
            logger.error(f"Error cargando cookies: {e}")
            return False
    
    def tiene_sesion_facebook(self):
        """Verificar si hay cookies guardadas"""
        return os.path.exists(self.cookies_file)
    
    # ============================================
    # SCRAPING MERCADOLIBRE
    # ============================================
    
    def scrapear_mercadolibre(self, marca, modelo, año, version=None):
        """Scraping real con API de MercadoLibre"""
        logger.info("🛒 Scrapeando MercadoLibre...")
        
        try:
            query = f"{marca} {modelo} {año}"
            if version:
                query += f" {version}"
            
            url = f"https://api.mercadolibre.com/sites/MLC/search?q={quote_plus(query)}&category=MLC1744&limit=50"
            
            response = requests.get(url, timeout=15)
            
            if response.status_code != 200:
                logger.warning(f"MercadoLibre HTTP {response.status_code}")
                return []
            
            data = response.json()
            
            publicaciones = []
            for item in data.get('results', []):
                precio = item.get('price', 0)
                titulo = item.get('title', '')
                
                # Filtros
                if precio < 1000000 or precio > 100000000:
                    continue
                
                if marca.lower() not in titulo.lower() or modelo.lower() not in titulo.lower():
                    continue
                
                publicaciones.append({
                    'precio': precio,
                    'titulo': titulo,
                    'url': item.get('permalink', ''),
                    'plataforma': 'MercadoLibre'
                })
            
            logger.info(f"✅ MercadoLibre: {len(publicaciones)} publicaciones")
            return publicaciones[:30]
            
        except Exception as e:
            logger.error(f"Error MercadoLibre: {e}")
            return []
    
    # ============================================
    # SCRAPING CHILEAUTOS
    # ============================================
    
    def scrapear_chileautos(self, marca, modelo, año, version=None):
        """Scraping Chileautos extrayendo precios del HTML"""
        logger.info("🏪 Scrapeando Chileautos...")
        
        try:
            marca_url = marca.lower().replace(' ', '-')
            modelo_url = modelo.lower().replace(' ', '-')
            url = f"https://www.chileautos.cl/vehiculos/{marca_url}/{modelo_url}"
            
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            }
            
            response = requests.get(url, headers=headers, timeout=15)
            
            if response.status_code != 200:
                logger.warning(f"Chileautos HTTP {response.status_code}")
                return []
            
            html = response.text
            
            # Extraer precios con regex
            regex_precio = r'\$\s*(\d{1,3}(?:\.\d{3})*)'
            matches = re.findall(regex_precio, html)
            
            precios = []
            for match in matches:
                try:
                    precio = int(match.replace('.', ''))
                    if 1000000 < precio < 100000000:
                        precios.append(precio)
                except:
                    continue
            
            # Eliminar duplicados
            precios_unicos = list(set(precios))[:20]
            
            publicaciones = []
            for precio in precios_unicos:
                publicaciones.append({
                    'precio': precio,
                    'titulo': f"{marca} {modelo} {año}",
                    'url': url,
                    'plataforma': 'Chileautos'
                })
            
            logger.info(f"✅ Chileautos: {len(publicaciones)} publicaciones")
            return publicaciones
            
        except Exception as e:
            logger.error(f"Error Chileautos: {e}")
            return []
    
    # ============================================
    # SCRAPING FACEBOOK
    # ============================================
    
    def scrapear_facebook(self, marca, modelo, año, version=None):
        """Scraping Facebook Marketplace con Selenium"""
        logger.info("📱 Scrapeando Facebook Marketplace...")
        
        # Verificar si hay sesión
        if not self.tiene_sesion_facebook():
            logger.warning("No hay sesión de Facebook guardada")
            return []
        
        driver = self._get_driver()
        if not driver:
            logger.error("No se pudo crear driver")
            return []
        
        try:
            # Cargar cookies
            if not self._load_facebook_cookies(driver):
                logger.warning("No se pudieron cargar las cookies")
                return []
            
            # Construir URL de búsqueda
            query = f"{marca} {modelo} {año}"
            if version:
                query += f" {version}"
            
            search_url = f"https://www.facebook.com/marketplace/santiago/search?query={quote_plus(query)}"
            
            driver.get(search_url)
            time.sleep(5)
            
            # Verificar si estamos en Marketplace
            if 'login' in driver.current_url.lower():
                logger.warning("Sesión expirada, necesita re-login")
                return []
            
            # Scroll para cargar más resultados
            for _ in range(3):
                driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(2)
            
            # Extraer publicaciones
            publicaciones = []
            
            # Facebook tiene estructura dinámica, intentar varios selectores
            try:
                # Intentar encontrar elementos de precio
                price_elements = driver.find_elements(By.XPATH, "//*[contains(text(), '$') or contains(text(), 'CLP')]")
                
                for element in price_elements[:30]:
                    try:
                        text = element.text
                        # Extraer precio
                        match = re.search(r'\$\s*(\d[\d\.,]*)', text)
                        if match:
                            precio_str = match.group(1).replace('.', '').replace(',', '')
                            precio = int(precio_str)
                            
                            if 1000000 < precio < 100000000:
                                # Intentar obtener link
                                try:
                                    link_element = element.find_element(By.XPATH, "./ancestor::a")
                                    url = link_element.get_attribute('href')
                                except:
                                    url = search_url
                                
                                publicaciones.append({
                                    'precio': precio,
                                    'titulo': f"{marca} {modelo} {año}",
                                    'url': url,
                                    'plataforma': 'Facebook'
                                })
                    except:
                        continue
                
                # Eliminar duplicados por precio
                seen_precios = set()
                pubs_unicas = []
                for pub in publicaciones:
                    if pub['precio'] not in seen_precios:
                        seen_precios.add(pub['precio'])
                        pubs_unicas.append(pub)
                
                logger.info(f"✅ Facebook: {len(pubs_unicas)} publicaciones")
                return pubs_unicas[:25]
                
            except Exception as e:
                logger.error(f"Error extrayendo datos de Facebook: {e}")
                return []
            
        except Exception as e:
            logger.error(f"Error Facebook: {e}")
            return []
    
    # ============================================
    # ANÁLISIS
    # ============================================
    
    def analizar_estadisticas(self, publicaciones):
        """Análisis estadístico de publicaciones"""
        if not publicaciones:
            return None
        
        precios = [p['precio'] for p in publicaciones]
        n = len(precios)
        
        # Promedio y desviación
        promedio = sum(precios) / n
        varianza = sum((p - promedio) ** 2 for p in precios) / n
        desviacion = varianza ** 0.5
        
        # Detectar outliers (±2σ)
        pubs_con_flag = []
        for pub in publicaciones:
            z_score = abs((pub['precio'] - promedio) / desviacion) if desviacion > 0 else 0
            pubs_con_flag.append({
                **pub,
                'isOutlier': z_score > 2
            })
        
        validas = [p for p in pubs_con_flag if not p['isOutlier']]
        
        if not validas:
            validas = pubs_con_flag
        
        precios_validos = [p['precio'] for p in validas]
        promedio_limpio = sum(precios_validos) / len(precios_validos)
        
        # Por plataforma
        por_plataforma = {}
        for plat_nombre in ['Chileautos', 'Facebook', 'MercadoLibre']:
            pubs_plat = [p for p in validas if p['plataforma'] == plat_nombre]
            precios_plat = [p['precio'] for p in pubs_plat]
            
            por_plataforma[plat_nombre] = {
                'promedio': sum(precios_plat) / len(precios_plat) if precios_plat else 0,
                'cantidad': len([p for p in publicaciones if p['plataforma'] == plat_nombre]),
                'validas': len(pubs_plat)
            }
        
        return {
            'promedioLimpio': round(promedio_limpio),
            'min': min(precios_validos),
            'max': max(precios_validos),
            'totalPubs': n,
            'pubsValidas': len(validas),
            'outliers': n - len(validas),
            'porPlataforma': por_plataforma,
            'publicaciones': pubs_con_flag
        }
    
    # ============================================
    # BÚSQUEDA PRINCIPAL
    # ============================================
    
    def buscar_vehiculo(self, marca, modelo, version, año):
        """Búsqueda completa en las 3 plataformas"""
        logger.info(f"\n🔍 Búsqueda: {marca} {modelo} {version or '(sin versión)'} {año}")
        
        try:
            # Scraping de las 3 plataformas
            pubs_mercadolibre = self.scrapear_mercadolibre(marca, modelo, año, version)
            pubs_chileautos = self.scrapear_chileautos(marca, modelo, año, version)
            pubs_facebook = self.scrapear_facebook(marca, modelo, año, version)
            
            # Combinar
            todas_pubs = pubs_mercadolibre + pubs_chileautos + pubs_facebook
            
            logger.info(f"📊 Total: {len(todas_pubs)} publicaciones")
            
            if not todas_pubs:
                return {
                    'success': False,
                    'message': 'No se encontraron publicaciones.\n\nSugerencias:\n• Verifica ortografía\n• Intenta sin versión\n• Usa vehículo más común\n• Verifica que tengas sesión de Facebook activa'
                }
            
            # Análisis
            analisis = self.analizar_estadisticas(todas_pubs)
            
            if not analisis:
                return {
                    'success': False,
                    'message': 'Error al analizar resultados'
                }
            
            return {
                'success': True,
                'data': analisis
            }
            
        except Exception as e:
            logger.error(f"Error en búsqueda: {e}")
            return {
                'success': False,
                'message': f'Error: {str(e)}'
            }
        finally:
            # No cerramos el driver para reutilizarlo
            pass
