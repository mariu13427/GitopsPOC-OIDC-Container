variable "environment" {}
variable "app_name" {}
variable "instance_class" {}
variable "db_name" {}

# 1. Crear Base de Datos
resource "aws_db_instance" "main" {
  identifier        = "${var.environment}-${var.app_name}-db"
  instance_class    = var.instance_class
  allocated_storage = 20
  engine            = "postgres"
  db_name           = var.db_name
  username          = "dbadmin"
  password          = random_password.password.result
  skip_final_snapshot = true
}

# 2. Generar Password
resource "random_password" "password" {
  length  = 16
  special = false
}

# 3. Guardar Secretos en AWS Secrets Manager (El "Pegamento" con GitOps)
resource "aws_secretsmanager_secret" "db_creds" {
  name = "${var.environment}/${var.app_name}/database"
  description = "Managed by Terraform - Do not edit manually"
}

resource "aws_secretsmanager_secret_version" "db_creds_val" {
  secret_id     = aws_secretsmanager_secret.db_creds.id
  secret_string = jsonencode({
    username = aws_db_instance.main.username
    password = random_password.password.result
    host     = aws_db_instance.main.address
    port     = aws_db_instance.main.port
    dbname   = var.db_name
    
    # Connection string completa si es preferida
    url      = "postgres://${aws_db_instance.main.username}:${random_password.password.result}@${aws_db_instance.main.address}:${aws_db_instance.main.port}/${var.db_name}"
  })
}

output "db_endpoint" {
  value = aws_db_instance.main.address
}
