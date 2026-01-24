
#!/bin/bash

# Variables
CLUSTER_NAME="eks-cloud"
NAMESPACE="servicea"
SERVICE_ACCOUNT="service-a-sa"
ROLE_NAME="service-a-role"
ACCOUNT_ID=$(aws sts get-caller-identity --query "Account" --output text)

# Obtener el OIDC Provider del cluster
OIDC_PROVIDER=$(aws eks describe-cluster --name $CLUSTER_NAME --query "cluster.identity.oidc.issuer" --output text | sed -e "s/^https:\/\///")

echo "OIDC Provider: $OIDC_PROVIDER"

# Crear política de confianza para el rol
cat <<EOF > trust-policy.json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::$ACCOUNT_ID:oidc-provider/$OIDC_PROVIDER"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "$OIDC_PROVIDER:sub": "system:serviceaccount:$NAMESPACE:$SERVICE_ACCOUNT"
        }
      }
    }
  ]
}
EOF

# Crear el rol IAM
aws iam create-role --role-name $ROLE_NAME --assume-role-policy-document file://trust-policy.json

# Adjuntar una política (ejemplo: acceso S3 de solo lectura)
aws iam attach-role-policy --role-name $ROLE_NAME --policy-arn arn:aws:iam::aws:policy/AmazonS3ReadOnlyAccess

# Anotar el ServiceAccount con el ARN del rol
ROLE_ARN="arn:aws:iam::$ACCOUNT_ID:role/$ROLE_NAME"
kubectl annotate serviceaccount $SERVICE_ACCOUNT -n $NAMESPACE eks.amazonaws.com/role-arn=$ROLE_ARN --overwrite

echo "✅ IRSA habilitado para $SERVICE_ACCOUNT en el namespace $NAMESPACE con el rol $ROLE_NAME"
