from diagrams import Diagram, Cluster, Edge
from diagrams.onprem.vcs import Git, Github
from diagrams.onprem.ci import GithubActions
from diagrams.onprem.gitops import Argocd
from diagrams.k8s.infra import Node
from diagrams.k8s.compute import Pod
from diagrams.onprem.monitoring import Prometheus, Grafana
from diagrams.onprem.container import Docker
from diagrams.saas.chat import Slack
from diagrams.custom import Custom

# GitOps Workflow Diagram similar to the reference image
# Context: EKS, OIDC, Cross-Account, ArgoCD

with Diagram("Enterprise GitOps Workflow - 2026", show=False, direction="LR", filename="gitops_workflow_2026"):
    
    with Cluster("1. Developer Workflow"):
        devs = Custom("Developers", "./gitopsapps/argocd/icons/user.png") # Placeholder if icon not found, will rely on default if needed or just Git
        git_push = Git("Git Push")
        
        with Cluster("CI Pipeline"):
            ci = GithubActions("Build & Scan")
            docker_scan = Docker("Docker Scan")
            ci >> docker_scan

        devs >> git_push >> ci

    with Cluster("2. GitOps Config Repositories"):
        with Cluster("Platform Repo"):
            platform_repo = Github("Infra/Base Config")
        
        with Cluster("App Repo"):
            app_repo = Github("App Manifests\n(Helm/Kustomize)")

        ci >> Edge(label="Update Image Tag") >> app_repo

    with Cluster("3. GitOps Control Plane (Management Cluster)"):
        argocd = Argocd("Argo CD\n(Control Plane)")
        app_set = Argocd("ApplicationSet\nController")
        
        argocd >> app_set
        platform_repo >> Edge(label="Sync") >> argocd
        app_repo >> Edge(label="Sync") >> argocd

    with Cluster("4. Target Environments"):
        
        with Cluster("AWS Account A - EKS (Dev/Staging)"):
            dev_cluster = Node("Dev Cluster")
            staging_env = Pod("Staging Env\n(E2E Tests)")
            dev_env = Pod("Dev Env\n(Analysis)")
            
            # Promotion Flow
            staging_env >> Edge(label="Promotion") >> dev_env

        with Cluster("AWS Account B - EKS (Production)"):
            prod_cluster = Node("Prod Cluster")
            prod_rollout = Argocd("Argo Rollouts")
            
            with Cluster("Traffic Management"):
                traffic_100 = Pod("100% Traffic")
                canary = Pod("Canary")
            
            prod_rollout >> canary
            prod_rollout >> traffic_100

        # Connecting ArgoCD to Clusters
        app_set >> Edge(label="Deploy") >> dev_cluster
        app_set >> Edge(label="Deploy") >> prod_cluster

    with Cluster("5. Observability & Feedback"):
        prom = Prometheus("Metrics")
        grafana = Grafana("Dashboards")
        slack = Slack("Notifications")

        dev_env >> prom
        prod_cluster >> prom >> grafana
        
        # Feedback loop
        prom >> Edge(style="dashed", label="Analysis") >> prod_rollout
        prod_rollout >> Edge(color="red", label="Auto-Rollback") >> slack

