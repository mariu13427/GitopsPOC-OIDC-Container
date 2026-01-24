# Implementation Plan

- [x] 1. Crear estructura del proyecto y configuración base
  - Crear directorio `eks-oidc-poc/` con subdirectorios para service-a y service-b
  - Crear archivo `.gitignore` para Python
  - Crear `README.md` con descripción general de la POC
  - _Requirements: 10.1, 10.4_

- [x] 2. Implementar módulo de configuración
  - [x] 2.1 Crear `service-a/config.py` con clase AppConfig
    - Implementar dataclass AppConfig con todos los campos necesarios
    - Implementar función `load_config()` que lee variables de entorno
    - Implementar validación de configuración requerida
    - Agregar valores por defecto para configuraciones opcionales
    - _Requirements: 8.1, 8.2, 8.3, 8.4_
  
  - [x] 2.2 Crear `service-a/exceptions.py` con excepciones personalizadas
    - Definir `TokenNotFoundError`, `TokenValidationError`, `AudienceMismatchError`
    - Definir `ServiceBConnectionError`, `ServiceBAuthError`, `ServiceBTimeoutError`
    - Definir `MissingConfigError`, `InvalidConfigError`
    - _Requirements: 9.1, 9.2, 9.3_

- [x] 3. Implementar TokenManager
  - [x] 3.1 Crear `service-a/token_manager.py` con clase TokenManager
    - Implementar `__init__()` que acepta token_path y expected_audience
    - Implementar método `get_token()` que lee el archivo del filesystem
    - Implementar manejo de error cuando el archivo no existe
    - _Requirements: 3.1, 3.2_
  
  - [x] 3.2 Implementar validación de JWT en TokenManager
    - Implementar método `validate_token()` que decodifica JWT sin verificar firma
    - Extraer y validar claim de audiencia
    - Implementar método `is_token_expired()` que verifica expiración
    - Agregar logging detallado de validación
    - _Requirements: 3.3, 3.4, 9.2_
  
  - [x] 3.3 Escribir tests unitarios para TokenManager
    - Test lectura exitosa de token
    - Test error cuando archivo no existe
    - Test validación de audiencia correcta
    - Test validación de audiencia incorrecta
    - Test detección de token expirado
    - _Requirements: 3.1, 3.2, 3.3_

- [x] 4. Implementar ServiceBClient
  - [x] 4.1 Crear `service-a/service_b_client.py` con clase ServiceBClient
    - Implementar `__init__()` que acepta base_url y token_manager
    - Configurar sesión de requests con connection pooling
    - Configurar timeouts (connection: 5s, read: 10s)
    - _Requirements: 4.1, 4.5_
  
  - [x] 4.2 Implementar método call_service_b
    - Obtener token usando token_manager.get_token()
    - Construir headers con Authorization Bearer
    - Hacer petición HTTP GET/POST al endpoint
    - Implementar manejo de errores HTTP (401, 403, timeout)
    - Agregar logging de peticiones y respuestas
    - _Requirements: 4.2, 4.3, 4.4, 9.3_
  
  - [x] 4.3 Escribir tests unitarios para ServiceBClient
    - Test construcción correcta de headers
    - Test manejo de respuesta exitosa (200)
    - Test manejo de error de autenticación (401, 403)
    - Test manejo de timeout
    - Mock de token_manager y requests
    - _Requirements: 4.2, 4.3, 4.4_

- [x] 5. Implementar aplicación Flask
  - [x] 5.1 Crear `service-a/app.py` con aplicación Flask básica
    - Inicializar Flask app
    - Cargar configuración usando config.load_config()
    - Inicializar TokenManager y ServiceBClient
    - Configurar logging estructurado con nivel configurable
    - _Requirements: 1.1, 8.5, 9.5_
  
  - [x] 5.2 Implementar endpoint /hello
    - Crear ruta GET /hello
    - Obtener token y extraer información (audiencia, expiración)
    - Retornar JSON con mensaje, timestamp, y token_info
    - Implementar logging de petición
    - _Requirements: 1.1, 1.2, 1.3, 1.5_
  
  - [x] 5.3 Implementar endpoint /call-service-b
    - Crear ruta GET /call-service-b
    - Usar ServiceBClient para hacer petición al servicio B
    - Retornar respuesta del servicio B con metadata
    - Implementar manejo de errores con códigos HTTP apropiados
    - _Requirements: 1.4, 3.5, 4.2, 4.3_
  
  - [x] 5.4 Implementar endpoint /health
    - Crear ruta GET /health
    - Verificar que el archivo de token existe
    - Retornar status 200 si todo está OK, 503 si hay problemas
    - _Requirements: 6.4_
  
  - [x] 5.5 Escribir tests unitarios para endpoints Flask
    - Test endpoint /hello retorna 200 con estructura correcta
    - Test endpoint /call-service-b con token válido
    - Test endpoint /health retorna 200
    - Test manejo de errores en endpoints
    - _Requirements: 1.1, 1.2, 1.3_

- [x] 6. Crear Dockerfile y dependencias
  - [x] 6.1 Crear `service-a/requirements.txt`
    - Agregar Flask, requests, PyJWT, python-dotenv
    - Agregar pytest, pytest-mock para testing
    - Especificar versiones específicas
    - _Requirements: 1.1, 3.3_
  
  - [x] 6.2 Crear `service-a/Dockerfile`
    - Usar imagen base python:3.11-slim
    - Copiar requirements.txt e instalar dependencias
    - Copiar código de la aplicación
    - Configurar usuario no-root
    - Exponer puerto 8080
    - Definir CMD para ejecutar Flask
    - _Requirements: 1.1_

- [x] 7. Crear manifiestos de Kubernetes para Service A
  - [x] 7.1 Crear `service-a/k8s/serviceaccount.yaml`
    - Definir ServiceAccount estándar sin anotaciones especiales
    - Configurar namespace default
    - _Requirements: 2.1_
  
  - [x] 7.2 Crear `service-a/k8s/configmap.yaml`
    - Definir ConfigMap con SERVICE_B_URL, OIDC_AUDIENCE, LOG_LEVEL
    - Usar valores de ejemplo/placeholder
    - _Requirements: 8.1, 8.2, 8.5_
  
  - [x] 7.3 Crear `service-a/k8s/deployment.yaml`
    - Definir Deployment con referencia al ServiceAccount
    - Configurar volumen proyectado con serviceAccountToken
    - Especificar audiencia personalizada "custom-audience"
    - Configurar expirationSeconds: 3600
    - Montar volumen en /var/run/secrets/tokens
    - Configurar variables de entorno desde ConfigMap
    - Configurar liveness y readiness probes
    - _Requirements: 2.2, 2.3, 2.4, 2.5, 6.1, 6.2, 6.4, 6.5_
  
  - [x] 7.4 Crear `service-a/k8s/service.yaml`
    - Definir Service tipo ClusterIP
    - Exponer puerto 80 apuntando a targetPort 8080
    - Configurar selector para el Deployment
    - _Requirements: 6.3_
  
  - [x] 7.5 Crear `service-a/k8s/ingress.yaml`
    - Definir Ingress con anotaciones para ALB o NGINX
    - Configurar regla de routing al Service
    - Agregar comentarios con opciones de configuración
    - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5_

- [x] 8. Crear Service B simple para testing
  - [x] 8.1 Crear `service-b/app.py` con Flask app simple
    - Implementar endpoint GET /api/endpoint que retorna JSON
    - Incluir timestamp y mensaje en respuesta
    - Agregar logging de peticiones recibidas
    - _Requirements: 1.4, 4.4_
  
  - [x] 8.2 Crear `service-b/requirements.txt` y `service-b/Dockerfile`
    - Agregar Flask en requirements.txt
    - Crear Dockerfile similar al de service-a
    - _Requirements: 1.4_
  
  - [x] 8.3 Crear `service-b/k8s/deployment.yaml` y `service-b/k8s/service.yaml`
    - Definir Deployment básico con label app: service-b
    - Definir Service tipo ClusterIP
    - _Requirements: 1.4_

- [x] 9. Crear manifiestos de Istio para Service B
  - [x] 9.1 Crear `service-b/istio/request-authentication.yaml`
    - Definir RequestAuthentication con selector para service-b
    - Configurar jwtRules con issuer del cluster A (placeholder)
    - Configurar jwksUri del OIDC provider del cluster A
    - Especificar audiences: ["custom-audience"]
    - Agregar comentarios con instrucciones para obtener OIDC issuer
    - _Requirements: 7.1, 7.2_
  
  - [x] 9.2 Crear `service-b/istio/authorization-policy.yaml`
    - Definir AuthorizationPolicy con selector para service-b
    - Configurar action: ALLOW
    - Requerir requestPrincipals válidos
    - Validar claim de audiencia "custom-audience"
    - _Requirements: 7.3, 7.4, 7.5_

- [x] 10. Crear documentación de deployment
  - [x] 10.1 Crear `eks-oidc-poc/README.md` principal
    - Documentar arquitectura general de la POC
    - Listar prerequisitos (EKS clusters, Istio, kubectl)
    - Incluir diagrama de flujo de autenticación
    - _Requirements: 10.1, 10.4_
  
  - [x] 10.2 Crear `eks-oidc-poc/docs/deployment-guide.md`
    - Documentar pasos para obtener OIDC issuer del cluster A
    - Documentar deployment de Service A en cluster A
    - Documentar deployment de Istio configs en cluster B
    - Documentar deployment de Service B en cluster B
    - Incluir comandos kubectl específicos
    - _Requirements: 10.1, 10.4_
  
  - [x] 10.3 Crear `eks-oidc-poc/docs/testing-guide.md`
    - Documentar cómo verificar que el token se genera correctamente
    - Incluir comandos para decodificar JWT
    - Documentar pruebas con curl para validar integración
    - Incluir ejemplos de peticiones exitosas y fallidas
    - Documentar troubleshooting común
    - _Requirements: 10.3, 10.5_
  
  - [x] 10.4 Crear `eks-oidc-poc/docs/istio-configuration.md`
    - Documentar en detalle RequestAuthentication
    - Documentar en detalle AuthorizationPolicy
    - Incluir ejemplos de configuración avanzada
    - Explicar cómo Istio valida los tokens
    - _Requirements: 10.2_

- [ ] 11. Crear scripts de utilidad
  - [ ] 11.1 Crear `eks-oidc-poc/scripts/decode-token.sh`
    - Script para extraer y decodificar token del pod
    - Mostrar claims del JWT de forma legible
    - _Requirements: 10.3_
  
  - [ ] 11.2 Crear `eks-oidc-poc/scripts/test-integration.sh`
    - Script para probar la integración end-to-end
    - Hacer petición al endpoint /call-service-b
    - Verificar respuesta exitosa
    - _Requirements: 10.5_
  
  - [ ] 11.3 Crear `eks-oidc-poc/scripts/get-oidc-issuer.sh`
    - Script para obtener OIDC issuer del cluster EKS
    - Usar AWS CLI para consultar cluster
    - _Requirements: 10.4_

- [ ] 12. Integrar logging estructurado
  - [ ] 12.1 Actualizar app.py para usar logging estructurado JSON
    - Configurar formato JSON para logs
    - Incluir campos: timestamp, level, service, event, request_id
    - Implementar middleware para generar request_id
    - _Requirements: 9.5_
  
  - [ ] 12.2 Agregar logging en puntos clave
    - Log cuando se lee el token
    - Log cuando se valida el token
    - Log cuando se hace petición a service B
    - Log de errores con contexto completo
    - _Requirements: 9.1, 9.2, 9.3, 9.4_

- [ ] 13. Crear tests de integración
  - [ ] 13.1 Crear `service-a/tests/integration/test_token_projection.py`
    - Test que verifica montaje del volumen proyectado
    - Test que verifica audiencia del token
    - Requiere ambiente de Kubernetes para ejecutar
    - _Requirements: 2.3, 2.4, 2.5_
  
  - [ ] 13.2 Crear `service-a/tests/integration/test_end_to_end.py`
    - Test que llama al endpoint /call-service-b
    - Verificar respuesta exitosa del service B
    - Requiere ambos servicios desplegados
    - _Requirements: 1.4, 4.2, 4.4_

- [ ] 14. Crear configuración de ejemplo
  - [ ] 14.1 Crear `eks-oidc-poc/.env.example`
    - Incluir todas las variables de entorno necesarias
    - Agregar comentarios explicativos
    - Incluir valores de ejemplo
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5_
  
  - [ ] 14.2 Crear `eks-oidc-poc/k8s-values-example.yaml`
    - Incluir valores de ejemplo para los manifiestos
    - Documentar qué valores deben ser reemplazados
    - _Requirements: 10.1, 10.4_
