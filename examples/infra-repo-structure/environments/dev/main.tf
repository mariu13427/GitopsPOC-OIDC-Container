module "postgres_db" {
  source = "../../modules/database"

  environment = "dev"
  app_name    = "payment-service"
  
  # Configuración específica de DEV
  instance_class = "db.t3.micro"
  db_name        = "payments_dev"
}

# Output para mostrar qué se creó
output "db_endpoint" {
  value = module.postgres_db.db_endpoint
}
