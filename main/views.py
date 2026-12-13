from django.shortcuts import render, redirect
from django.http import HttpResponse
from main.models import User
from igdb.wrapper import IGDBWrapper
from datetime import date
from pathlib import Path
from time import sleep
import boto3, botocore.exceptions, environ, json, random, requests

# Load environment variables
env = environ.Env()
environ.Env.read_env(Path(__file__).resolve().parent.parent / '.env')

# Set up globals
s3 = None
igdb_wrapper = None
db_filename = 'db.sqlite3'
db_path = Path(__file__).resolve().parent.parent / db_filename


# s3_client begin
def s3_client():

    client = None

    if env.get_value('AWS_ACCESS_KEY', default=None) and env.get_value('AWS_SECRET_ACCESS_KEY', default=None):
    
        # Local deployment, init with key fields
        client = boto3.client(
            's3',
            aws_access_key_id=env('AWS_ACCESS_KEY'),
            aws_secret_access_key=env('AWS_SECRET_ACCESS_KEY'),
        )

    else:

        # EC2 deployment, no fields
        client = boto3.client('s3')

    return client

# s3_client end


# idgb_request begin
def igdb_request(endpoint, fields, options):
    
    # Convert fields and options list to strings
    field_string = ', '.join(fields)
    options_string = '; '.join(options)

    # Make the request
    # Convert results to JSON
    # Get JSON from single-item list
    result = json.loads(igdb_wrapper.api_request(endpoint, f'fields {field_string}; {options_string};'))[0]
    print(result)

    # Sleep 1/4 of a second between requests
    # The IGDB API only accepts 4 requests per second
    sleep(0.25)

    # Finally, return the JSON
    return result

# idgb_request end


# idgb_info begin
def igdb_info(game_fields, context):

    # Get globals
    global env
    global igdb_wrapper

    # Access IGDB API
    token_request = try_except('igdb_token')
    token = token_request.json()['access_token']

    # Initialize IGDB wrapper
    igdb_wrapper = IGDBWrapper(env('IGDB_CLIENT_ID'), token)

    # Get highest game id
    highest_result = try_except('igdb_request', ['games', ['id'], ['limit 1']])

    # Establish random offset with highest ID
    random_offset = random.randint(1, int(highest_result.get('id')))

    # Find a random game
    game_result = try_except('igdb_request', ['games', game_fields, ['limit 1', f'offset {random_offset}']])
    context['game_name'] = game_result['name']

    # Check if cover is available
    if 'cover' in game_result:

        # Get cover and use large version rather than thumbnail
        cover_result = igdb_request('covers', ['url'], [f'where id={game_result["cover"]}'])
        context['game_cover'] = cover_result['url'].replace('t_thumb', 't_cover_big')

    # Check if release date is available
    if 'first_release_date' in game_result:

        # Convert release date from UNIX timestamp
        release_date_result = date.fromtimestamp(game_result['first_release_date'])
        context['game_release_date'] = release_date_result.strftime('%B %d, %Y')
    
    # Check if genres are available
    if 'genres' in game_result:

        game_genres = []

        # Iterate through genre IDs
        for genre in game_result['genres']:

            # Get each genre and populate the genre list
            genre_result = igdb_request('genres', ['name'], [f'where id={genre}'])
            game_genres.append(genre_result['name'])

        context['game_genres'] = ', '.join(game_genres)

    # Check if involved companies are available
    if 'involved_companies' in game_result:

        game_developers = []
        game_publishers = []
        
        # Iterate through involvement IDs
        for involved_company in game_result['involved_companies']:

            # Get company involvement
            involvement_result = igdb_request('involved_companies', ['company', 'developer', 'publisher'], [f'where id={involved_company}'])
            
            # Get company name
            company_result = igdb_request('companies', ['name'], [f'where id={involvement_result["company"]}'])

            # Check if company is developer
            if involvement_result['developer']:

                # Add to developer list
                game_developers.append(company_result['name'])

            # Check if company is publisher
            if involvement_result['publisher']:

                # Add to publisher list
                game_publishers.append(company_result['name'])

        context['game_developers'] = ', '.join(game_developers)
        context['game_publishers'] = ', '.join(game_publishers)

    if 'screenshots' in game_result:

        # Iterate through screenshot IDs
        i = 0
        for screenshot in game_result['screenshots']:

            # Stop after finding 3 screenshots
            if i > 2:
                break
            else:
                i += 1

            # Get screenshot at largest size
            screenshot_result = igdb_request('screenshots', ['url'], [f'where id={screenshot}'])
            context['game_screenshots'].append(screenshot_result['url'].replace('t_thumb', 't_screenshot_big'))

    # Check if summary is available
    if 'summary' in game_result:
        
        # Get game summary
        context['game_summary'] = game_result['summary']

# idgb_info end


# try_except begin
def try_except(type, data=None):

    result = None
    
    try:
        if type == 's3_client':

            # S3 client init
            result = s3_client()

        if type == 's3_download':

            # S3 download
            result = s3.download_file(env('AWS_BUCKET'), data[0], data[1])   

        if type == 's3_get':

            # S3 file check
            result = s3.head_object(Bucket=env('AWS_BUCKET'), Key=data[0])

        if type == 's3_upload':

            # S3 upload
            result = s3.upload_file(data[0], env('AWS_BUCKET'), data[1])

        elif type == 'igdb_request':

            # IGDB game request
            result = igdb_request(data[0], data[1], data[2])

        elif type == 'igdb_token':

            # IGDB token request
            result = requests.post(f'https://id.twitch.tv/oauth2/token?client_id={env("IGDB_CLIENT_ID")}&client_secret={env("IGDB_CLIENT_SECRET")}&grant_type=client_credentials')
    
    except requests.exceptions.HTTPError as code:

        # HTTP error
        print(f'Request error - {type}: HTTPError ({code})')

    except requests.exceptions.ConnectionError:

        # Connection error
        print(f'Request error - {type}: ConnectionError')
    
    except requests.exceptions.Timeout:

        # Timeout error
        print(f'Request error - {type}: Timeout')

    except botocore.exceptions.ClientError as code:

        # S3 client error
        if type == 's3_get':

            # File error, print result
            result = None

    return result

# try_except end


# Initialize S3
s3 = try_except('s3_client')

# Check if data exists in S3
if try_except('s3_get', [db_filename]):

    # Download data
    try_except('s3_download', [db_filename, db_path])
    print('Existing S3 data found, downloaded')

else:

    # Do nothing
    print('No data found in S3')


# ------------------------------------------------------------------------------------------------------------------------
# ------------------------------------------------------------------------------------------------------------------------
# Views
# ------------------------------------------------------------------------------------------------------------------------
# ------------------------------------------------------------------------------------------------------------------------


# Login begin
def login(request):

    # Get global
    global saved_user

    # Set up context
    context = {
        'message': None
    }

    if request.method == "POST":
        if 'login' in request.POST: # The Login button was pressed

            # Login determination variable
            can_login = False

            # Get username and passsword
            username = request.POST.get('username')
            password = request.POST.get('password')

            # Create username if doesn't exist
            user, created = User.objects.get_or_create(username=username)

            # Determine if user already exists
            if created:

                # New user
                print(f'New user registered: {username}')

                # Set password
                user.password = password
                user.save()

                # Upload data
                try_except('s3_upload', [db_path, db_filename])

                # Enable login
                can_login = True

            else:

                # Existing user
                print(f'Existing user found: {username}')

                # Verify password
                if password == user.password:

                    # Password match, enable login
                    can_login = True
                
                else:

                    # No password patch, show error
                    context['message'] = 'Incorrect password.'

            if can_login:

                # Save user, redirect to finder
                return redirect('finder')

    return render(request, 'main/login.html', context)

# Login end


# Finder begin
def finder(request, user=None):

    # Set up context with placeholder values
    context = {
        'game_name': None,
        'game_cover': 'https://images.igdb.com/igdb/image/upload/t_cover_big/nocover.png',
        'game_developers': 'N/A',
        'game_genres': 'N/A',
        'game_publishers': 'N/A',
        'game_release_date': 'N/A',
        'game_screenshots': [],
        'game_summary': 'N/A',
    }

    # Select game information to query for
    game_fields = [
        'cover',
        'first_release_date',
        'genres',
        'involved_companies',
        'name',
        'screenshots',
        'summary',
    ]

    if request.method == "POST":
        if 'next' in request.POST: # The Next button was pressed
            
            # Get game info
            igdb_info(game_fields, context)
            
    return render(request, 'main/finder.html', context)

# Finder end