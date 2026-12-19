Fault Tolerance and Application Recovery (BHS9W8)

1. Role of a Deployment:
Declaratively manages the desired state of application Pods, handles rolling updates, and supports rollbacks.

2. Role of a ReplicaSet:
Ensures that a specified number of identical Pod replicas are running at any given time.

3. Role of a Service:
Provides a stable virtual IP address and DNS name, load-balancing traffic across healthy backend Pods.

4. Why deleting a Pod does not permanently break the application:
When a Pod is deleted, the ReplicaSet immediately detects that the current count is below the desired count and creates a replacement Pod. Meanwhile, the Service routes traffic only to ready Pods.

5. What happens to the HPA replica count when a Python Pod is deleted:
The HPA desired replica count remains unchanged; the ReplicaSet simply schedules a new Pod to maintain the replica count set by the HPA.
