from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from scraper import AutoValueScraper
import logging

app = Flask(__name__)
CORS(app)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Instancia del scraper
scraper = AutoValueScraper()

@app.route('/api/buscar', methods=['POST'])
def buscar():
    try:
        data = request.json
        marca = data.get('marca', '').strip()
        modelo = data.get('modelo', '').strip()
        version = data.get('version', '').strip()
        año = data.get('año', '').strip()
        
        if not marca or not modelo or not año:
            return jsonify({
                'success': False,
                'message': 'Marca, Modelo y Año son obligatorios'
            }), 400
        
        logger.info(f"Búsqueda: {marca} {modelo} {version} {año}")
        
        # Realizar scraping
        resultado = scraper.buscar_vehiculo(marca, modelo, version, año)
        
        if not resultado['success']:
            return jsonify(resultado), 200
        
        return jsonify(resultado), 200
        
    except Exception as e:
        logger.error(f"Error en búsqueda: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error del servidor: {str(e)}'
        }), 500

@app.route('/api/facebook/login', methods=['POST'])
def facebook_login():
    """
    Endpoint para inicializar sesión de Facebook
    El usuario debe enviar credenciales la primera vez
    """
    try:
        data = request.json
        email = data.get('email')
        password = data.get('password')
        
        if not email or not password:
            return jsonify({
                'success': False,
                'message': 'Email y contraseña requeridos'
            }), 400
        
        success = scraper.login_facebook(email, password)
        
        if success:
            return jsonify({
                'success': True,
                'message': 'Login exitoso. Cookies guardadas para futuras búsquedas.'
            }), 200
        else:
            return jsonify({
                'success': False,
                'message': 'Error en login. Verifica credenciales.'
            }), 400
            
    except Exception as e:
        logger.error(f"Error en login Facebook: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500

@app.route('/api/facebook/status', methods=['GET'])
def facebook_status():
    """
    Verifica si hay sesión de Facebook activa
    """
    has_session = scraper.tiene_sesion_facebook()
    return jsonify({
        'logged_in': has_session,
        'message': 'Sesión activa' if has_session else 'No hay sesión'
    }), 200

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'}), 200

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)
