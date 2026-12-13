# NextLvl
NextLvl scours over 40 years of video game releases to find the next game for you to play.

## Deployment
1. Set up an EC2 server running Amazon Linux.
2. Create an empty S3 bucket.
3. On the EC2 server, install Git.
```bash
sudo dnf install git
```
4. Clone the repository.
```bash
git clone https://github.com/hmuli/NextLvl
```
5. Enter the repository folder.
```bash
cd NextLvl
```
6. Create a Python virtual environment.
```bash
python3 -m venv .venv
```
7. Activate the Python virtual environment.
```bash
source .venv/bin/activate
```
8. Install the Python dependencies.
```bash
python3 -m pip install boto3 Django django-environ igdb-api-v4
```
9. Create the environment file.
```bash
nano .env
```
```bash
IGDB_CLIENT_ID='<igdb-client-id>' # IGDB client ID
IGDB_CLIENT_SECRET='<igdb-client-secret>' # IGDB client secret
ALLOWED_HOSTS=localhost,127.0.0.1 # Allowed hosts
SECRET_KEY='<secret-key>' # Django secret key
AWS_BUCKET='<s3-bucket>' # AWS S3 bucket name
AWS_ACCESS_KEY='<aws-access-key>' # AWS access key
AWS_SECRET_ACCESS_KEY='<aws-secret-access-key>' # AWS secret access key
```
10. Apply the first-time data migrations.
```bash
python3 manage.py migrate
```
11. Run the Django server.
```bash
python3 manage.py runserver 0.0.0.0:8000
```