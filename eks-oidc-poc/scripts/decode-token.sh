#!/bin/bash

# Script to extract and decode OIDC token from Service A pod
# This script helps verify that the token is being generated correctly with the expected claims

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default values
NAMESPACE="default"
POD_NAME=""
TOKEN_PATH="/var/run/secrets/tokens/oidc-token"

# Function to print usage
usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Extract and decode OIDC token from Service A pod"
    echo ""
    echo "Options:"
    echo "  -n, --namespace NAMESPACE    Kubernetes namespace (default: default)"
    echo "  -p, --pod POD_NAME          Pod name (if not provided, will auto-detect)"
    echo "  -t, --token-path PATH       Token path in pod (default: /var/run/secrets/tokens/oidc-token)"
    echo "  -h, --help                  Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0                                    # Auto-detect pod in default namespace"
    echo "  $0 -n production                      # Auto-detect pod in production namespace"
    echo "  $0 -p service-a-7d8f9c5b4-xyz12      # Use specific pod name"
    exit 1
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -n|--namespace)
            NAMESPACE="$2"
            shift 2
            ;;
        -p|--pod)
            POD_NAME="$2"
            shift 2
            ;;
        -t|--token-path)
            TOKEN_PATH="$2"
            shift 2
            ;;
        -h|--help)
            usage
            ;;
        *)
            echo -e "${RED}Error: Unknown option $1${NC}"
            usage
            ;;
    esac
done

# Function to check if required commands are available
check_requirements() {
    local missing_commands=()
    
    if ! command -v kubectl &> /dev/null; then
        missing_commands+=("kubectl")
    fi
    
    if ! command -v jq &> /dev/null; then
        missing_commands+=("jq")
    fi
    
    if ! command -v base64 &> /dev/null; then
        missing_commands+=("base64")
    fi
    
    if [ ${#missing_commands[@]} -ne 0 ]; then
        echo -e "${RED}Error: Missing required commands: ${missing_commands[*]}${NC}"
        echo "Please install the missing commands and try again."
        exit 1
    fi
}

# Function to auto-detect pod name
detect_pod() {
    echo -e "${YELLOW}Auto-detecting Service A pod in namespace: $NAMESPACE${NC}"
    
    local pods=$(kubectl get pods -n "$NAMESPACE" -l app=service-a -o jsonpath='{.items[*].metadata.name}' 2>/dev/null)
    
    if [ -z "$pods" ]; then
        echo -e "${RED}Error: No pods found with label app=service-a in namespace $NAMESPACE${NC}"
        echo "Please specify the pod name manually with -p option"
        exit 1
    fi
    
    # Get the first pod if multiple exist
    POD_NAME=$(echo $pods | awk '{print $1}')
    
    if [ -z "$POD_NAME" ]; then
        echo -e "${RED}Error: Could not detect pod name${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}Found pod: $POD_NAME${NC}"
}

# Function to extract token from pod
extract_token() {
    echo -e "\n${YELLOW}Extracting token from pod...${NC}"
    
    local token=$(kubectl exec -n "$NAMESPACE" "$POD_NAME" -- cat "$TOKEN_PATH" 2>/dev/null)
    
    if [ -z "$token" ]; then
        echo -e "${RED}Error: Could not extract token from pod${NC}"
        echo "Token path: $TOKEN_PATH"
        echo "Please verify that:"
        echo "  1. The pod is running"
        echo "  2. The token path is correct"
        echo "  3. The projected volume is mounted correctly"
        exit 1
    fi
    
    echo "$token"
}

# Function to decode JWT
decode_jwt() {
    local token=$1
    
    # JWT has three parts separated by dots: header.payload.signature
    local header=$(echo "$token" | cut -d'.' -f1)
    local payload=$(echo "$token" | cut -d'.' -f2)
    
    # Decode header
    echo -e "\n${GREEN}=== JWT Header ===${NC}"
    echo "$header" | base64 -d 2>/dev/null | jq . || echo "$header" | base64 -D 2>/dev/null | jq .
    
    # Decode payload
    echo -e "\n${GREEN}=== JWT Payload (Claims) ===${NC}"
    echo "$payload" | base64 -d 2>/dev/null | jq . || echo "$payload" | base64 -D 2>/dev/null | jq .
    
    # Extract and display key claims
    echo -e "\n${GREEN}=== Key Claims Summary ===${NC}"
    
    local decoded_payload=$(echo "$payload" | base64 -d 2>/dev/null || echo "$payload" | base64 -D 2>/dev/null)
    
    local audience=$(echo "$decoded_payload" | jq -r '.aud // .aud[0] // "N/A"')
    local issuer=$(echo "$decoded_payload" | jq -r '.iss // "N/A"')
    local subject=$(echo "$decoded_payload" | jq -r '.sub // "N/A"')
    local exp=$(echo "$decoded_payload" | jq -r '.exp // "N/A"')
    local iat=$(echo "$decoded_payload" | jq -r '.iat // "N/A"')
    
    echo "Audience (aud):  $audience"
    echo "Issuer (iss):    $issuer"
    echo "Subject (sub):   $subject"
    
    if [ "$exp" != "N/A" ]; then
        local exp_date=$(date -r "$exp" 2>/dev/null || date -d "@$exp" 2>/dev/null || echo "N/A")
        local current_time=$(date +%s)
        local time_until_exp=$((exp - current_time))
        
        echo "Issued At (iat): $(date -r "$iat" 2>/dev/null || date -d "@$iat" 2>/dev/null || echo "N/A")"
        echo "Expires At (exp): $exp_date"
        
        if [ $time_until_exp -gt 0 ]; then
            local minutes=$((time_until_exp / 60))
            echo -e "Time Until Expiry: ${GREEN}$minutes minutes ($time_until_exp seconds)${NC}"
        else
            echo -e "Time Until Expiry: ${RED}EXPIRED${NC}"
        fi
    fi
    
    # Display Kubernetes-specific claims if present
    local k8s_namespace=$(echo "$decoded_payload" | jq -r '.["kubernetes.io"].namespace // "N/A"')
    local k8s_sa=$(echo "$decoded_payload" | jq -r '.["kubernetes.io"].serviceaccount.name // "N/A"')
    local k8s_pod=$(echo "$decoded_payload" | jq -r '.["kubernetes.io"].pod.name // "N/A"')
    
    if [ "$k8s_namespace" != "N/A" ]; then
        echo -e "\n${GREEN}=== Kubernetes Claims ===${NC}"
        echo "Namespace:       $k8s_namespace"
        echo "ServiceAccount:  $k8s_sa"
        echo "Pod Name:        $k8s_pod"
    fi
}

# Main execution
main() {
    echo -e "${GREEN}=== OIDC Token Decoder ===${NC}"
    
    # Check requirements
    check_requirements
    
    # Auto-detect pod if not provided
    if [ -z "$POD_NAME" ]; then
        detect_pod
    fi
    
    # Verify pod exists and is running
    echo -e "\n${YELLOW}Verifying pod status...${NC}"
    local pod_status=$(kubectl get pod -n "$NAMESPACE" "$POD_NAME" -o jsonpath='{.status.phase}' 2>/dev/null)
    
    if [ -z "$pod_status" ]; then
        echo -e "${RED}Error: Pod $POD_NAME not found in namespace $NAMESPACE${NC}"
        exit 1
    fi
    
    if [ "$pod_status" != "Running" ]; then
        echo -e "${YELLOW}Warning: Pod status is $pod_status (not Running)${NC}"
    else
        echo -e "${GREEN}Pod is running${NC}"
    fi
    
    # Extract token
    local token=$(extract_token)
    
    if [ -z "$token" ]; then
        echo -e "${RED}Error: Token is empty${NC}"
        exit 1
    fi
    
    echo -e "${GREEN}Token extracted successfully${NC}"
    echo -e "\n${YELLOW}Raw Token (first 50 characters):${NC}"
    echo "${token:0:50}..."
    
    # Decode and display token
    decode_jwt "$token"
    
    echo -e "\n${GREEN}=== Token Validation Complete ===${NC}"
}

# Run main function
main
