# AWS EKS application deployment

## Responsibilities and end-to-end workflow

AWS operates the EKS control plane (API server, scheduler, controllers and etcd). The DevOps engineer configures cluster access, compute capacity, networking, workload identity, add-ons, monitoring and application releases. Managed node groups automate node lifecycle operations; the engineer still plans and initiates node version and AMI updates. Fargate removes EC2 node administration for supported workloads.

A deployment workflow starts with application source and a Dockerfile. Build and test a container image with a unique release tag; authenticate to Amazon ECR, tag the image with the private registry URI and push it. Configure kubectl for the target EKS cluster using aws eks update-kubeconfig, confirm the context and namespace, then apply Deployment and Service manifests referencing the ECR image. Verify rollout status, ready replicas, logs and application health through the Service. If rollout fails, diagnose events and consider rolling back to the previous tested release. Automate these steps in CI/CD while keeping permissions scoped.

## Build a container image

Use a Dockerfile that starts from an approved base image, installs dependencies, copies application code and defines the startup command. Test the image locally before publishing. Match the node CPU architecture; a laptop's arm64 image cannot run on an amd64-only node without a compatible build.

For an existing application that serves HTTP on port 8080:

```bash
docker build -t study-demo:v1 .
docker run --rm -p 8080:8080 study-demo:v1
```

In a separate terminal, test the application, then stop the test container. In a pipeline use a unique tag or verified digest rather than a mutable latest tag.

## Authenticate and push to Amazon ECR

Assume an existing private ECR repository named study-demo and a usable AWS CLI session with narrowly scoped push permissions. Set REGION and ACCOUNT_ID for your sandbox account. The ECR registry URI includes the account ID and Region.

```bash
REGISTRY="$ACCOUNT_ID.dkr.ecr.$REGION.amazonaws.com"
IMAGE="$REGISTRY/study-demo:v1"
aws ecr get-login-password --region "$REGION" |
  docker login --username AWS --password-stdin "$REGISTRY"
docker tag study-demo:v1 "$IMAGE"
docker push "$IMAGE"
```

Use the same image URI in the Deployment. The runtime image-pull identity is separate from the CI push identity. EC2 node roles or the Fargate pod execution role need pull permissions. Private nodes require network connectivity to ECR and image layers in S3, via approved egress or appropriate endpoints.

## Configure and verify cluster access

This example assumes an existing sandbox EKS cluster, suitable compute capacity and an authorized operator. It does not create a cluster. Set CLUSTER and REGION to your own values.

```bash
aws sts get-caller-identity
aws eks update-kubeconfig --region "$REGION" --name "$CLUSTER"
kubectl config current-context
kubectl get nodes
kubectl auth can-i create deployments -n study-demo
```

The identity must be allowed to authenticate and have the intended Kubernetes permissions. Check API endpoint connectivity, access entries or the cluster's configured authentication mechanism and RBAC. A successful AWS identity lookup does not grant Kubernetes authorization.

## Deploy the application

For an existing study-demo namespace, save a Deployment manifest and a ClusterIP Service manifest. Replace the example image URI with the image actually published to ECR. Set selectors consistently, configure resource requests and limits and use a readiness probe suitable for your application's real health endpoint.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: study-demo
  namespace: study-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: study-demo
  template:
    metadata:
      labels:
        app: study-demo
    spec:
      containers:
      - name: app
        image: ACCOUNT_ID.dkr.ecr.REGION.amazonaws.com/study-demo:v1
        ports:
        - containerPort: 8080
        resources:
          requests:
            cpu: 100m
            memory: 128Mi
          limits:
            cpu: 500m
            memory: 256Mi
        readinessProbe:
          httpGet:
            path: /health
            port: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: study-demo
  namespace: study-demo
spec:
  selector:
    app: study-demo
  ports:
  - port: 80
    targetPort: 8080
  type: ClusterIP
```

Save the example as app.yaml, substitute image and health endpoint, check permissions, create the namespace if authorized and absent, and apply:

```bash
kubectl create namespace study-demo
kubectl apply -f app.yaml
```

A ClusterIP Service is internal. Use port-forward for local verification; external exposure requires a deliberately configured ingress or load balancer, routing, TLS and security controls.

## Verify rollout and troubleshoot

Check rollout status and verify ready replicas, Service endpoints, logs and the application's response. A Running pod is not necessarily ready to serve traffic.

```bash
kubectl -n study-demo rollout status deployment/study-demo --timeout=120s
kubectl -n study-demo get deployments,pods,services,endpointslices
kubectl -n study-demo logs deployment/study-demo
kubectl -n study-demo port-forward service/study-demo 8080:80
```

While port-forward runs, request http://localhost:8080/health from another terminal. Use the actual application's health path. For Pending pods inspect resource requests, node capacity and scheduling events. For ImagePullBackOff verify image URI, architecture, pull permissions and network access. For CrashLoopBackOff inspect logs including previous container logs and events.

If an approved rollback is required, use rollout history and rollout undo for the Deployment; verify again. ConfigMap, Secret, Service and database changes may need separate rollback plans. In GitOps, revert the desired state in Git instead of relying on a manual change that the controller may overwrite.

## Operational considerations

Automate build, test, registry publishing, manifest validation, deployment and verification with CI/CD. Use separate identities for pipeline and runtime, least privilege, image scanning, immutable references and environment-specific approvals. Store secrets outside source control. Add observability (metrics, logs and alerts), capacity management and a documented rollback process.

This is a learning workflow for a pre-existing sandbox, not a claim that resources were provisioned or an application was deployed. AWS resources can incur charges. Remove only your dedicated lab resources when finished.

References:
- https://docs.aws.amazon.com/eks/latest/userguide/managed-node-groups.html
- https://docs.aws.amazon.com/eks/latest/userguide/create-kubeconfig.html
- https://docs.aws.amazon.com/eks/latest/userguide/sample-deployment.html
- https://docs.aws.amazon.com/AmazonECR/latest/userguide/docker-push-ecr-image.html
- https://kubernetes.io/docs/concepts/workloads/controllers/deployment/
