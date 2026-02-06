#!/usr/bin/env python3
"""
Demo App para A/B Testing con Argo Rollouts
Simula una tienda online con dos variantes de página de producto
"""

import os
import time
import random
from datetime import datetime
from flask import Flask, request, render_template, jsonify, make_response
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
import logging

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Configuración de la aplicación
VARIANT = os.getenv('VARIANT', 'a')  # 'a' o 'b'
VERSION = os.getenv('VERSION', 'v1.0.0')
FEATURE_NEW_UI = os.getenv('FEATURE_FLAG_NEW_UI', 'false').lower() == 'true'
ALGORITHM_VERSION = os.getenv('ALGORITHM_VERSION', 'v1')

# Métricas de Prometheus
http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status_code', 'variant']
)

http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint', 'variant']
)

# Métricas de negocio para A/B Testing
conversions_total = Counter(
    'conversions_total',
    'Total conversions (purchases)',
    ['variant', 'product_id']
)

page_views_total = Counter(
    'page_views_total',
    'Total page views',
    ['variant', 'page']
)

clicks_total = Counter(
    'clicks_total',
    'Total clicks on elements',
    ['variant', 'element', 'page']
)

time_on_page_seconds = Histogram(
    'time_on_page_seconds',
    'Time spent on page in seconds',
    ['variant', 'page']
)

revenue_total = Counter(
    'revenue_total',
    'Total revenue generated',
    ['variant', 'product_id']
)

bounce_rate = Gauge(
    'bounce_rate',
    'Current bounce rate percentage',
    ['variant']
)

# Productos de ejemplo
PRODUCTS = {
    'laptop-pro': {
        'name': 'Laptop Pro 15"',
        'price': 1299.99,
        'description': 'High-performance laptop for professionals'
    },
    'smartphone-x': {
        'name': 'Smartphone X',
        'price': 899.99,
        'description': 'Latest smartphone with advanced features'
    },
    'tablet-air': {
        'name': 'Tablet Air',
        'price': 599.99,
        'description': 'Lightweight tablet for productivity'
    }
}

def track_request(endpoint):
    """Decorator para trackear requests"""
    def decorator(func):
        def wrapper(*args, **kwargs):
            start_time = time.time()
            
            try:
                response = func(*args, **kwargs)
                status_code = getattr(response, 'status_code', 200)
                
                # Trackear métricas
                http_requests_total.labels(
                    method=request.method,
                    endpoint=endpoint,
                    status_code=status_code,
                    variant=VARIANT
                ).inc()
                
                duration = time.time() - start_time
                http_request_duration_seconds.labels(
                    method=request.method,
                    endpoint=endpoint,
                    variant=VARIANT
                ).observe(duration)
                
                return response
                
            except Exception as e:
                http_requests_total.labels(
                    method=request.method,
                    endpoint=endpoint,
                    status_code=500,
                    variant=VARIANT
                ).inc()
                raise
                
        wrapper.__name__ = func.__name__
        return wrapper
    return decorator

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'variant': VARIANT,
        'version': VERSION,
        'timestamp': datetime.utcnow().isoformat()
    })

@app.route('/ready')
def ready():
    """Readiness check endpoint"""
    return jsonify({
        'status': 'ready',
        'variant': VARIANT,
        'version': VERSION
    })

@app.route('/metrics')
def metrics():
    """Prometheus metrics endpoint"""
    return make_response(generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST})

@app.route('/')
@track_request('home')
def home():
    """Página principal"""
    page_views_total.labels(variant=VARIANT, page='home').inc()
    
    # Simular tiempo en página
    session_start = time.time()
    
    return render_template(
        'home.html',
        variant=VARIANT,
        version=VERSION,
        feature_new_ui=FEATURE_NEW_UI,
        products=PRODUCTS,
        session_start=session_start
    )

@app.route('/product/<product_id>')
@track_request('product')
def product_page(product_id):
    """Página de producto - aquí ocurre el A/B Testing"""
    if product_id not in PRODUCTS:
        return jsonify({'error': 'Product not found'}), 404
    
    page_views_total.labels(variant=VARIANT, page='product').inc()
    
    product = PRODUCTS[product_id]
    
    # Lógica específica por variante
    if VARIANT == 'a':
        # Variante A: Diseño clásico
        template = 'product_variant_a.html'
        cta_text = 'Add to Cart'
        show_reviews = False
        show_recommendations = False
    else:
        # Variante B: Nuevo diseño con mejoras
        template = 'product_variant_b.html'
        cta_text = 'Buy Now - Free Shipping!'
        show_reviews = True
        show_recommendations = True
    
    return render_template(
        template,
        variant=VARIANT,
        version=VERSION,
        product=product,
        product_id=product_id,
        cta_text=cta_text,
        show_reviews=show_reviews,
        show_recommendations=show_recommendations,
        algorithm_version=ALGORITHM_VERSION
    )

@app.route('/api/click', methods=['POST'])
@track_request('click')
def track_click():
    """API para trackear clicks"""
    data = request.get_json()
    
    element = data.get('element', 'unknown')
    page = data.get('page', 'unknown')
    
    clicks_total.labels(
        variant=VARIANT,
        element=element,
        page=page
    ).inc()
    
    logger.info(f"Click tracked: variant={VARIANT}, element={element}, page={page}")
    
    return jsonify({'status': 'tracked'})

@app.route('/api/time-on-page', methods=['POST'])
@track_request('time-tracking')
def track_time_on_page():
    """API para trackear tiempo en página"""
    data = request.get_json()
    
    duration = data.get('duration', 0)
    page = data.get('page', 'unknown')
    
    time_on_page_seconds.labels(
        variant=VARIANT,
        page=page
    ).observe(duration)
    
    return jsonify({'status': 'tracked'})

@app.route('/api/purchase', methods=['POST'])
@track_request('purchase')
def track_purchase():
    """API para trackear conversiones (compras)"""
    data = request.get_json()
    
    product_id = data.get('product_id')
    amount = data.get('amount', 0)
    
    if product_id in PRODUCTS:
        # Trackear conversión
        conversions_total.labels(
            variant=VARIANT,
            product_id=product_id
        ).inc()
        
        # Trackear revenue
        revenue_total.labels(
            variant=VARIANT,
            product_id=product_id
        ).inc(amount)
        
        logger.info(f"Purchase tracked: variant={VARIANT}, product={product_id}, amount=${amount}")
        
        # Simular diferentes tasas de conversión por variante
        if VARIANT == 'b':
            # Variante B tiene 15% más probabilidad de conversión
            success_rate = 0.85
        else:
            success_rate = 0.75
        
        if random.random() < success_rate:
            return jsonify({
                'status': 'success',
                'message': 'Purchase completed successfully!',
                'variant': VARIANT
            })
        else:
            return jsonify({
                'status': 'failed',
                'message': 'Purchase failed. Please try again.',
                'variant': VARIANT
            }), 400
    
    return jsonify({'error': 'Invalid product'}), 400

@app.route('/api/stats')
@track_request('stats')
def get_stats():
    """API para obtener estadísticas de la variante"""
    return jsonify({
        'variant': VARIANT,
        'version': VERSION,
        'feature_new_ui': FEATURE_NEW_UI,
        'algorithm_version': ALGORITHM_VERSION,
        'uptime': time.time(),
        'products_count': len(PRODUCTS)
    })

@app.route('/simulate-load')
@track_request('simulate')
def simulate_load():
    """Endpoint para simular carga y generar métricas"""
    # Simular diferentes comportamientos por variante
    if VARIANT == 'b':
        # Variante B: Mejor performance
        delay = random.uniform(0.1, 0.3)
        error_rate = 0.02  # 2% error rate
    else:
        # Variante A: Performance baseline
        delay = random.uniform(0.2, 0.5)
        error_rate = 0.05  # 5% error rate
    
    time.sleep(delay)
    
    # Simular errores ocasionales
    if random.random() < error_rate:
        return jsonify({'error': 'Simulated error'}), 500
    
    return jsonify({
        'status': 'success',
        'variant': VARIANT,
        'delay': delay
    })

if __name__ == '__main__':
    logger.info(f"Starting A/B Testing Demo App - Variant {VARIANT.upper()}")
    logger.info(f"Version: {VERSION}")
    logger.info(f"Feature New UI: {FEATURE_NEW_UI}")
    logger.info(f"Algorithm Version: {ALGORITHM_VERSION}")
    
    app.run(host='0.0.0.0', port=8080, debug=False)