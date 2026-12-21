# Customer Data Handling Standard
## Data classification
Northwind classifies information as Public, Internal, Confidential or Restricted. Customer personal
data is always Restricted. Access to Restricted data is limited to named employees with a business
need, and every access is logged and reviewed quarterly.
## Encryption
Restricted data must be encrypted in transit with TLS 1.2 or higher and encrypted at rest with
AES-256. Encryption keys are rotated every 12 months.


## Retention and deletion
After a contract ends, customer data is retained for 90 days so that the customer can export it, and
is then permanently deleted. Backups containing the data are purged within a further 35 days.
Deletion requests from customers are completed within 30 days.
## Data export
Customers can export their data at any time in CSV or JSON format from the admin console.
Exports of more than 10 GB are prepared within 3 business days.


## Breach notification
Affected customers must be notified of a confirmed personal data breach without undue delay and
no later than 72 hours after discovery. The notification describes the nature of the breach, the data
affected and the mitigation steps taken. Regulators are notified where required by law.
## Subprocessors
Northwind publishes the list of subprocessors on its trust page and gives customers 30 days notice
before adding a new one.
