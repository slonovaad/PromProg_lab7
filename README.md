# ИПР. Лабораторная работа №7
Слонова Анна, М8О-101БВ-25

## Описание приложения
ToDo List приложение с бэкендом на Python (Flask), фронтендом на Next.js и БД Postgresql.
Позволяет добавлять/удалять задачи и отмечать их, как выполненные

Архитектура:
```
  +----------+      +----------+      +----------+ 
  | Фронтенд | <--> |  Бэкенд  | <--> |    БД    |
  +----------+      +----------+      +----------+
```

Образы публикуются на DockerHub:
- [Бэкенд](https://hub.docker.com/repository/docker/annsln/todo-app-backend)
- [Фронтенд](https://hub.docker.com/repository/docker/annsln/todo-app-frontend/general)

## Observability

- **Prometheus**
- **Grafana**
- **Grafana Tempo**

Метрики бэкенда:
- `flask_http_request_total` - счётчик HTTP запросов
- `flask_http_request_duration_seconds` - длительность запросов
- `todos_created_total` - создано задач
- `todos_deleted_total` - удалено задач
- `todos_completed_total` - выполнено задач

## Скриншоты
- docs/screenshots/lab7/prometheus-tagrets.png - targets в prometheus
- grafana-metrics-1.png - grafana метрики бэкенда часть 1
- grafana-metrics-2.png - grafana метрики бэкенда часть 2
- grafana-traces-1.png - трейсы часть 1
- grafana-traces-2.png - трейсы часть 2

## Инструкции к запуску
### Запуск через Docker Compose
**Создание ```.env``` файла**

По примеру из ```.env.example```

**Запуск**

```docker compose up -d```

**Проверка метрик**
- Бэкенд API: http://localhost:5000/api/health
- Метрики: http://localhost:5000/metrics
- Prometheus: http://localhost:9090/targets
- Grafana: http://localhost:3001 (admin/admin)
- Tempo: http://localhost:3200

**Создание тестового трафика**

```
curl -X POST http://localhost:5000/api/todos \
  -H "Content-Type: application/json" \
  -d '{"title": "test 1"}'

curl -X POST http://localhost:5000/api/todos \
  -H "Content-Type: application/json" \
  -d '{"title": "test 2"}'

curl http://localhost:5000/api/todos
curl http://localhost:5000/api/health
```


### Запуск в Kubernetes
**Создание infra/helm/postgresql/values-prod.yaml:**

```
postgres:
  user: todo_user
  password: <Пароль>
  db: todo_prod
  port: 5432
  storage: 10Gi
  image: postgres:15-alpine
```

**Создание k8s/helm/todo-app/values-prod.yaml:**

```
backend:
  image: annsln/todo-app-backend:main
  replicas: 2
  databaseUrl: "postgresql://todo_user:<Пароль>@postgresql:5432/todo_prod"
  flask:
    port: "5000"
    env: "production"
    debug: "false"

frontend:
  image: annsln/todo-app-frontend:ingress
  replicas: 2
  apiUrl: "http://backend:5000/api"

ingress:
  host: todo-app.local
```

**Деплой инфраструктуры:**

```
# dev
kubectl create namespace dev
helm upgrade --install postgresql infra/helm/postgresql \
  -f infra/helm/postgresql/values-dev.yaml \
  -n dev

# prod
kubectl create namespace prod
helm upgrade --install postgresql infra/helm/postgresql \
  -f infra/helm/postgresql/values-prod.yaml \
  -n prod
```

**Деплой приложения:**

Через Kustomize:

```
# dev
kubectl apply -k k8s/kustomization/overlays/dev

# prod
kubectl apply -k k8s/kustomization/overlays/prod
```

Через Helm:

```
# dev
helm upgrade --install todo-app k8s/helm/todo-app \
  -f k8s/helm/todo-app/values-dev.yaml \
  -n dev

# prod
helm upgrade --install todo-app k8s/helm/todo-app \
  -f k8s/helm/todo-app/values-prod.yaml \
  -n prod
```

**Маршрутизация домена:**

Прописать домен в файле локальной маршрутизации доменных имён. В файле должна присутствовать строка:

```127.0.0.1 todo-app.local```

Расположение файла:
 - Windows: ```C:\Windows\System32\drivers\etc\hosts```
 - Linux/macOS: ```/etc/hosts```

**Проверка работоспособности:**

```
# Healthcheck бэкенда
curl http://todo-app.local/api/health

# Проверка API
curl http://todo-app.local/api/todos

# Создание тестовой задачи
curl -X POST http://todo-app.local/api/todos \
  -H "Content-Type: application/json" \
  -d '{"title": "test todo"}'
```

Сайт будет доступен по адресу ```todo-app.local```