# ¿Dónde Insertar Build/Publish en Multi-ECR? (Anti-patrón)

Basándote en tu flujo, si decidieras usar **varios ECRs (uno por ambiente)**, tendrías que insertar el build en la fase **CD de cada ambiente**.

## ⚠️ Comparación: 1 ECR vs Multiple ECRs

### Opción A: UN ECR (Recomendado) - Build Once

```mermaid
graph LR
    subgraph CI ["🔨 CI (Build Once)"]
        Checkout["Checkout<br/>código"]
        Build["Build imagen<br/>sha-abc123"]
        Push["Push a ECR<br/>central"]
        UpdateConfig["Update<br/>version.yaml<br/>Dev"]
    end
    
    subgraph CD_Dev ["🚀 CD Dev"]
        PullDev["Pull imagen<br/>sha-abc123"]
        DeployDev["Deploy"]
    end
    
    subgraph Promote ["⬆️ Promotion"]
        CopyStaging["Copy version.yaml<br/>Dev → Staging"]
    end
    
    subgraph CD_Staging ["🚀 CD Staging"]
        PullStaging["Pull imagen<br/>sha-abc123<br/>(MISMO SHA)"]
        DeployStagingA["Deploy"]
    end
    
    subgraph Promote2 ["⬆️ Promotion"]
        CopyProd["Copy version.yaml<br/>Staging → Prod"]
    end
    
    subgraph CD_Prod ["🚀 CD Prod"]
        PullProd["Pull imagen<br/>sha-abc123<br/>(MISMO SHA)"]
        DeployProd["Deploy"]
    end
    
    Checkout --> Build --> Push --> UpdateConfig
    UpdateConfig --> PullDev --> DeployDev
    DeployDev --> CopyStaging
    CopyStaging --> PullStaging --> DeployStagingA
    DeployStagingA --> CopyProd
    CopyProd --> PullProd --> DeployProd
    
    style CI fill:#90EE90
    style CD_Dev fill:#87CEEB
    style CD_Staging fill:#87CEEB
    style CD_Prod fill:#87CEEB
```

✅ **Una imagen, tres deployments**

---

### Opción B: MULTIPLE ECRs (Anti-patrón) - Build en Cada CD Phase

```mermaid
graph LR
    subgraph CI ["❌ CI (Build Inicial)"]
        Checkout["Checkout código"]
        BuildCI["Build imagen"]
        PushDev["Push a DEV-ECR<br/>dev-ecr/payment:v1"]
        UpdateConfigDev["Update version.yaml Dev"]
    end
    
    subgraph CD_Dev ["🚀 CD Dev"]
        PullDev["Pull dev-ecr:v1"]
        DeployDev["Deploy Dev"]
    end
    
    subgraph Promote ["⬆️ Manual Promotion"]
        ManualTrigger["Trigger:<br/>Promote Dev→Staging"]
    end
    
    subgraph CD_Staging ["🚀 CD Staging<br/>(REBUILD!)"]
        RebuildStaging["❗ Build AGAIN<br/>Checkout same code"]
        PushStaging["Push a STAGING-ECR<br/>staging-ecr/payment:v1<br/>(Posiblemente DIFERENTE)"]
        UpdateConfigStaging["Update version.yaml Staging"]
        DeployStaging["Deploy Staging"]
    end
    
    subgraph Promote2 ["⬆️ Manual Promotion"]
        ManualTriggerProd["Trigger:<br/>Promote Staging→Prod"]
    end
    
    subgraph CD_Prod ["🚀 CD Prod<br/>(REBUILD AGAIN!)"]
        RebuildProd["❗ Build AGAIN<br/>apt-get update (v2.5)<br/>npm install (v9.1)"]
        PushProd["Push a PROD-ECR<br/>prod-ecr/payment:v1<br/>(¿DIFERENTE a staging?)"]
        UpdateConfigProd["Update version.yaml Prod"]
        DeployProd["Deploy Prod"]
    end
    
    Checkout --> BuildCI --> PushDev --> UpdateConfigDev
    UpdateConfigDev --> PullDev --> DeployDev
    DeployDev --> Promote
    Promote --> ManualTrigger
    ManualTrigger --> RebuildStaging
    RebuildStaging --> PushStaging --> UpdateConfigStaging --> DeployStaging
    DeployStaging --> Promote2
    Promote2 --> ManualTriggerProd
    ManualTriggerProd --> RebuildProd
    RebuildProd --> PushProd --> UpdateConfigProd --> DeployProd
    
    style CI fill:#FFB6C6
    style CD_Dev fill:#FFE4B5
    style CD_Staging fill:#FFE4B5
    style CD_Prod fill:#FFE4B5
```

❌ **Tres builds diferentes = tres imágenes posiblemente diferentes**

---

## 📍 Puntos Clave

| Punto | Build Once | Multi-ECR |
|-------|-----------|-----------|
| **¿Dónde se hace el build?** | CI (1 vez) | CI + cada fase CD (N veces) |
| **¿Dónde se hace el push?** | CI → ECR Central | CI → Dev-ECR; CD-Staging → Staging-ECR; CD-Prod → Prod-ECR |
| **¿Qué se promociona?** | El **TAG** (sha-abc123) | La **imagen reconstruida** (riesgo de diferencias) |
| **Complejidad CD** | Simple (solo pull) | Compleja (build + push en cada ambiente) |
| **Riesgo de divergencia** | Bajo | Alto |

---

## 🔴 Problema Real: ¿Dónde Insertar el Build en Multi-ECR?

Si usas múltiples ECRs, el flujo sería:

```yaml
# En CD de Staging (workflow que se dispara al promocionar)
- name: Rebuild for Staging Environment
  run: |
    # Clonas el MISMO código del commit
    git checkout ${{ github.sha }}
    
    # Pero cuando ejecutas "npm install" o "apt-get update"
    # en la máquina de staging podrías obtener versiones DIFERENTES
    docker build -t staging-ecr/payment:v1 .
    docker push staging-ecr/payment:v1

# En CD de Prod (workflow que se dispara al promocionar a Prod)
- name: Rebuild for Production Environment
  run: |
    git checkout ${{ github.sha }}
    
    # npm install VUELVE A EJECUTARSE
    # apt-get update VUELVE A EJECUTARSE
    # ¿Obtuviste las mismas versiones de librerías?
    docker build -t prod-ecr/payment:v1 .
    docker push prod-ecr/payment:v1
```

**El problema**: Entre el build de Staging y el build de Prod, podrían haber actualizaciones de librerías en los repositorios públicos (`npm`, `apt`, etc.), haciendo que la imagen de Prod sea **diferentes bits** de la de Staging.

---

## 🎯 Mi Recomendación

**NO hagas esto.** Si insistes en múltiples ECRs por compliance, copia la imagen, no la reconstruyas:

```yaml
# En lugar de rebuild en CD:
- name: Copy image from Dev-ECR to Prod-ECR
  run: |
    aws ecr batch-get-image \
      --repository-name dev-ecr/payment \
      --image-ids imageTag=v1 | \
    aws ecr put-image \
      --repository-name prod-ecr/payment
```

Pero incluso eso es sobrecarga. **Lo mejor sigue siendo: 1 ECR centralizado.**
