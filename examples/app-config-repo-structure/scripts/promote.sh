#!/bin/bash
set -e

# promote.sh
# Utilidad para promocionar configuración entre entornos siguiendo la estrategia Trunk-Based
# Uso: ./promote.sh [source_env] [target_env] [type]
# Ejemplo: ./promote.sh dev staging settings

SOURCE_ENV=$1
TARGET_ENV=$2
TYPE=$3

if [[ -z "$SOURCE_ENV" || -z "$TARGET_ENV" || -z "$TYPE" ]]; then
    echo "Usage: ./promote.sh [source_env] [target_env] [type]"
    echo "Types: settings, version"
    exit 1
fi

FILE_NAME="${TYPE}.yaml"
SOURCE_FILE="environments/${SOURCE_ENV}/${FILE_NAME}"
TARGET_FILE="environments/${TARGET_ENV}/${FILE_NAME}"

echo "🚀 Promoting ${TYPE} from ${SOURCE_ENV} to ${TARGET_ENV}"

# 1. Validaciones previas
if [[ ! -f "$SOURCE_FILE" ]]; then
    echo "❌ Source file $SOURCE_FILE does not exist"
    exit 1
fi

if [[ ! -d "environments/${TARGET_ENV}" ]]; then
    echo "❌ Target environment ${TARGET_ENV} does not exist"
    exit 1
fi

# 2. Copia del archivo (Promoción)
echo "📋 Copying $SOURCE_FILE to $TARGET_FILE"
cp "$SOURCE_FILE" "$TARGET_FILE"

# 3. Mostrar Diff
echo "🔍 Changes to apply:"
git diff "$TARGET_FILE"

# 4. Lógica de Commit (Simulada)
echo ""
if [[ "$TARGET_ENV" == "prod" ]]; then
    echo "⚠️  Target is PROD. Skipping auto-commit."
    echo "👉 Please create a Pull Request with the changes above."
    echo "👉 Ensure Change Order (CR) is approved."
else
    echo "✅ Target is ${TARGET_ENV}. Ready for Fast-Track commit."
    echo "   (In a real pipeline, this script would git commit & push now)"
fi
