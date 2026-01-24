# Requirements Document

## Introduction

Este feature implementa una prueba de concepto (POC) para la integración de servicios entre dos clusters EKS en diferentes cuentas AWS utilizando OIDC (OpenID Connect) con audiencia personalizada. El servicio A (Python "Hello World") se expondrá a través de un Ingress y será consumido por un servicio B en otro cluster EKS. La solución no utilizará el token del service account por defecto, sino que implementará un mecanismo de obtención y envío de tokens OIDC con audiencia personalizada.

## Requirements

### Requirement 1: Servicio Python con Endpoint Hello World

**User Story:** Como desarrollador, quiero un servicio Python simple que exponga un endpoint HTTP, para que pueda servir como servicio A en la integración OIDC cross-account.

#### Acceptance Criteria

1. WHEN el servicio Python se inicia THEN SHALL exponer un endpoint `/hello` que responda con un mensaje "Hello World"
2. WHEN se realiza una petición GET al endpoint `/hello` THEN el servicio SHALL retornar un código HTTP 200 con un payload JSON
3. WHEN el servicio recibe una petición THEN SHALL registrar logs de la petición incluyendo headers relevantes
4. IF el servicio recibe un token en el header `Authorization` THEN SHALL validar y extraer información del token JWT
5. WHEN el servicio valida un token OIDC THEN SHALL verificar la audiencia personalizada configurada

### Requirement 2: Configuración de Service Account con Token Proyectado

**User Story:** Como ingeniero de plataforma, quiero configurar un Service Account de Kubernetes con token proyectado y audiencia personalizada, para que el pod pueda obtener tokens OIDC sin usar el token por defecto.

#### Acceptance Criteria

1. WHEN se crea el Service Account THEN SHALL ser un Service Account estándar de Kubernetes sin anotaciones especiales de AWS
2. WHEN se configura el Deployment THEN SHALL incluir un volumen proyectado con `serviceAccountToken` y audiencia personalizada
3. WHEN el pod se monta con este Service Account THEN SHALL tener acceso al token proyectado en el filesystem
4. IF el volumen proyectado está configurado THEN el pod SHALL poder obtener tokens JWT con la audiencia personalizada especificada
5. WHEN se proyecta el token THEN SHALL estar disponible en el path configurado (ej: `/var/run/secrets/tokens/oidc-token`)

### Requirement 3: Lógica de Obtención de Token OIDC

**User Story:** Como desarrollador del servicio A, quiero implementar lógica para leer el token OIDC proyectado con audiencia personalizada, para que pueda enviarlo en peticiones al servicio B.

#### Acceptance Criteria

1. WHEN la aplicación inicia THEN SHALL leer el token OIDC del path proyectado configurado (ej: `/var/run/secrets/tokens/oidc-token`)
2. IF el archivo de token no existe THEN SHALL registrar un error y usar un mecanismo de fallback
3. WHEN se lee el token THEN SHALL decodificar el JWT y validar que contiene la audiencia personalizada esperada
4. WHEN el token está próximo a expirar THEN SHALL recargar el token del filesystem automáticamente
5. WHEN se realiza una petición al servicio B THEN SHALL incluir el token en el header `Authorization: Bearer <token>`

### Requirement 4: Cliente HTTP para Comunicación con Servicio B

**User Story:** Como desarrollador del servicio A, quiero implementar un cliente HTTP que envíe peticiones autenticadas al servicio B, para demostrar la integración cross-account con OIDC.

#### Acceptance Criteria

1. WHEN se configura el cliente HTTP THEN SHALL aceptar la URL del servicio B como variable de entorno
2. WHEN se realiza una petición al servicio B THEN SHALL incluir el token OIDC en el header `Authorization`
3. IF la petición al servicio B falla THEN SHALL registrar el error con detalles del código de respuesta
4. WHEN la petición es exitosa THEN SHALL retornar la respuesta del servicio B al cliente original
5. WHEN se realiza la petición THEN SHALL configurar timeouts apropiados (ej: 10 segundos)

### Requirement 5: Exposición del Servicio mediante Ingress

**User Story:** Como ingeniero de plataforma, quiero exponer el servicio A a través de un Ingress de Kubernetes, para que sea accesible desde fuera del cluster.

#### Acceptance Criteria

1. WHEN se crea el Ingress THEN SHALL configurar una ruta que apunte al Service del servicio A
2. WHEN se configura el Ingress THEN SHALL incluir anotaciones apropiadas para el Ingress Controller (ej: ALB, NGINX)
3. IF se usa AWS ALB Ingress Controller THEN SHALL configurar las anotaciones de esquema (internet-facing o internal)
4. WHEN el Ingress está activo THEN SHALL proporcionar una URL accesible para el servicio A
5. WHEN se accede al Ingress THEN SHALL enrutar correctamente las peticiones al pod del servicio A

### Requirement 6: Configuración de Deployment y Service de Kubernetes

**User Story:** Como ingeniero de plataforma, quiero definir manifiestos de Deployment y Service para el servicio A, para que se despliegue correctamente en el cluster EKS.

#### Acceptance Criteria

1. WHEN se crea el Deployment THEN SHALL referenciar el Service Account configurado con OIDC
2. WHEN se configura el Deployment THEN SHALL incluir variables de entorno necesarias (URL servicio B, audiencia, etc.)
3. WHEN se define el Service THEN SHALL exponer el puerto del contenedor (ej: 8080)
4. IF el Deployment incluye health checks THEN SHALL configurar liveness y readiness probes
5. WHEN el pod se despliega THEN SHALL montar correctamente los volúmenes proyectados del Service Account

### Requirement 7: Configuración de Istio RequestAuthentication y AuthorizationPolicy

**User Story:** Como ingeniero de seguridad, quiero configurar RequestAuthentication y AuthorizationPolicy de Istio para validar tokens OIDC, para asegurar que solo peticiones con tokens válidos puedan acceder al servicio B.

#### Acceptance Criteria

1. WHEN se crea el RequestAuthentication THEN SHALL configurar el JWKS URI del OIDC provider del cluster EKS
2. WHEN se configura el RequestAuthentication THEN SHALL especificar la audiencia personalizada esperada
3. WHEN se crea el AuthorizationPolicy THEN SHALL requerir que las peticiones incluyan un JWT válido
4. IF una petición no incluye token válido THEN Istio SHALL rechazar la petición con código 401 o 403
5. WHEN el token es válido y la audiencia coincide THEN Istio SHALL permitir el acceso al servicio B

### Requirement 8: Variables de Entorno y Configuración

**User Story:** Como desarrollador, quiero externalizar la configuración mediante variables de entorno, para que la aplicación sea configurable sin cambios en el código.

#### Acceptance Criteria

1. WHEN la aplicación inicia THEN SHALL leer la variable `SERVICE_B_URL` para la URL del servicio destino
2. WHEN la aplicación inicia THEN SHALL leer la variable `OIDC_AUDIENCE` para validar la audiencia del token
3. WHEN la aplicación inicia THEN SHALL leer la variable `TOKEN_PATH` con un valor por defecto si no está configurada
4. IF falta una variable de entorno requerida THEN SHALL registrar un warning y usar valores por defecto documentados
5. WHEN se configura el logging THEN SHALL respetar la variable `LOG_LEVEL` (DEBUG, INFO, WARNING, ERROR)

### Requirement 9: Manejo de Errores y Logging

**User Story:** Como operador del sistema, quiero que la aplicación registre logs detallados y maneje errores apropiadamente, para facilitar el troubleshooting de la integración OIDC.

#### Acceptance Criteria

1. WHEN ocurre un error leyendo el token THEN SHALL registrar el error con el path intentado
2. WHEN falla la validación del token THEN SHALL registrar los detalles del JWT (sin exponer información sensible)
3. WHEN falla la comunicación con el servicio B THEN SHALL registrar el código de error HTTP y mensaje
4. IF el token expira THEN SHALL registrar un evento de renovación del token
5. WHEN se inicia la aplicación THEN SHALL registrar la configuración cargada (sin exponer secretos)

### Requirement 10: Documentación de la POC

**User Story:** Como usuario de la POC, quiero documentación clara sobre cómo desplegar y probar la integración, para poder replicar la solución en otros entornos.

#### Acceptance Criteria

1. WHEN se entrega la POC THEN SHALL incluir un README con instrucciones de despliegue paso a paso
2. WHEN se documenta la POC THEN SHALL incluir ejemplos de configuración de RequestAuthentication y AuthorizationPolicy de Istio
3. WHEN se documenta la POC THEN SHALL incluir comandos para verificar que el token OIDC se genera correctamente
4. IF se requieren prerequisitos THEN SHALL documentar claramente (ej: OIDC provider configurado en EKS, Istio instalado)
5. WHEN se documenta el testing THEN SHALL incluir ejemplos de curl o scripts para probar la integración end-to-end
