import json
import boto3

runtime = boto3.client('runtime.sagemaker')

def lambda_handler(event, context):
    
    try:

        body = event.get('body')
        if isinstance(body, str):
            body = json.loads(body)

        # Unwrap the extra "body" layer if present
        if isinstance(body, dict) and set(body.keys()) == {'body'}:
            body = body['body']
            if isinstance(body, str):
                body = json.loads(body)

        response = runtime.invoke_endpoint(
            EndpointName='realestate-realtime',
            ContentType='application/json',
            Body=json.dumps(body)
        )

        result = json.loads(response['Body'].read().decode())

        return {
            'statusCode': 200,
            'body': json.dumps(result),
            'headers': {'Content-Type': 'application/json'}
        }

    except Exception as e:

        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)}),
            'headers': {'Content-Type': 'application/json'}
        }

