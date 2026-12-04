import os

import aws_cdk as cdk
from aws_cdk import (Duration, RemovalPolicy, Stack, aws_apigateway as apigw, aws_cloudwatch as cw,
                     aws_cognito as cognito, aws_dynamodb as ddb, aws_events as events,
                     aws_events_targets as targets, aws_iam as iam, aws_lambda as _lambda,
                     aws_lambda_event_sources as sources, aws_logs as logs, aws_s3 as s3, aws_sqs as sqs)
from constructs import Construct

ENVKEYS = ["COLLEGE_TZ", "BEDROCK_REGION", "EMBED_TEXT_MODEL_ID", "EMBED_IMAGE_MODEL_ID", "LLM_MODEL_ID",
           "EMBED_DIM", "ENABLE_IMAGE_EMBEDDINGS", "ENABLE_LLM_EVAL", "W_IMAGE", "W_DESCRIPTION", "W_STRUCTURED",
           "MATCH_MIN_SCORE", "MATCH_TOP_K", "DAILY_LIMIT", "SES_SENDER", "FRAUD_FOUND_THRESHOLD"]
DEFAULTS = {"COLLEGE_TZ": "Asia/Kolkata", "BEDROCK_REGION": "us-east-1", "SES_SENDER": "no-reply@example.com"}
EXCLUDES = ["frontend", "cdk", "tests", "sample_data", "scripts", ".git", "*.zip", "node_modules", "cdk.out",
            "__pycache__", "**/__pycache__/**", ".venv", ".venv/**", "**/.venv/**", ".env*", "*.md"]

# Add every frontend URL that will upload images (local dev + Vercel production/preview domains)
FRONTEND_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:3001",
    "http://localhost:5173",
    "https://findit-frontend-umber.vercel.app",
]
DRIVE_FRONTEND_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "https://findit-frontend-umber.vercel.app",
    "http://localhost:3001",
]


class FindItStack(Stack):
    def __init__(self, scope: Construct, cid: str, **kw):
        super().__init__(scope, cid, **kw)
        cfg = {k: os.environ[k] for k in ENVKEYS if os.environ.get(k)}
        for k, v in DEFAULTS.items():
            cfg.setdefault(k, v)

        # ---------- Data (all PAY_PER_REQUEST: no idle cost) ----------
        table = ddb.Table(self, "Table", partition_key=ddb.Attribute(name="PK", type=ddb.AttributeType.STRING),
                          sort_key=ddb.Attribute(name="SK", type=ddb.AttributeType.STRING),
                          billing_mode=ddb.BillingMode.PAY_PER_REQUEST, time_to_live_attribute="ttl",
                          point_in_time_recovery=True, removal_policy=RemovalPolicy.RETAIN)
        for i in (1, 2, 3):
            table.add_global_secondary_index(
                index_name=f"GSI{i}", partition_key=ddb.Attribute(name=f"GSI{i}PK", type=ddb.AttributeType.STRING),
                sort_key=ddb.Attribute(name=f"GSI{i}SK", type=ddb.AttributeType.STRING))
        audit = ddb.Table(self, "AuditTable", partition_key=ddb.Attribute(name="PK", type=ddb.AttributeType.STRING),
                          sort_key=ddb.Attribute(name="SK", type=ddb.AttributeType.STRING),
                          billing_mode=ddb.BillingMode.PAY_PER_REQUEST, removal_policy=RemovalPolicy.RETAIN)
        bucket = s3.Bucket(
            self, "Images",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True,
            encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=RemovalPolicy.RETAIN,
            cors=[s3.CorsRule(
                allowed_origins=FRONTEND_ORIGINS,
                allowed_methods=[s3.HttpMethods.GET, s3.HttpMethods.PUT,
                                 s3.HttpMethods.POST, s3.HttpMethods.HEAD],
                allowed_headers=["*"],
                exposed_headers=["ETag"],
                max_age=3000,
            )],
            lifecycle_rules=[s3.LifecycleRule(expiration=Duration.days(365))],
        )
        # Cloud Drive has its own bucket because the Lost & Found image bucket
        # intentionally expires objects after one year.
        drive_bucket = s3.Bucket(
            self, "CloudDriveFiles", block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            enforce_ssl=True, encryption=s3.BucketEncryption.S3_MANAGED,
            removal_policy=RemovalPolicy.RETAIN,
            cors=[s3.CorsRule(allowed_origins=DRIVE_FRONTEND_ORIGINS,
                              allowed_methods=[s3.HttpMethods.GET, s3.HttpMethods.PUT, s3.HttpMethods.HEAD],
                              allowed_headers=["*"], exposed_headers=["ETag"], max_age=3000)],
        )

        # ---------- Queues ----------
        def queue(name, timeout):
            dlq = sqs.Queue(self, f"{name}Dlq", retention_period=Duration.days(14))
            q = sqs.Queue(self, name, visibility_timeout=Duration.seconds(timeout),
                          dead_letter_queue=sqs.DeadLetterQueue(max_receive_count=3, queue=dlq))
            cw.Alarm(self, f"{name}DlqAlarm", metric=dlq.metric_approximate_number_of_messages_visible(),
                     threshold=1, evaluation_periods=1)
            return q
        match_q, notify_q = queue("MatchQueue", 180), queue("NotifyQueue", 60)

        # ---------- Lambdas ----------
        code = _lambda.Code.from_asset("..", exclude=EXCLUDES)
        env = {**cfg, "TABLE_NAME": table.table_name, "AUDIT_TABLE_NAME": audit.table_name,
               "BUCKET_NAME": bucket.bucket_name,
               "MATCH_QUEUE_URL": match_q.queue_url,
               "NOTIFY_QUEUE_URL": notify_q.queue_url}

        def fn(name, handler, timeout=30, mem=256):
            f = _lambda.Function(self, name, runtime=_lambda.Runtime.PYTHON_3_12, code=code, handler=handler,
                                 timeout=Duration.seconds(timeout), memory_size=mem, environment=env,
                                 log_retention=logs.RetentionDays.ONE_MONTH)
            cw.Alarm(self, f"{name}Errors", metric=f.metric_errors(period=Duration.minutes(5)),
                     threshold=3, evaluation_periods=1)
            return f

        api_fn = fn("ApiFn", "backend.handlers.api.handler")
        api_fn.add_environment("DRIVE_BUCKET_NAME", drive_bucket.bucket_name)
        matcher = fn("MatcherFn", "backend.handlers.matcher.handler", timeout=170, mem=512)
        notifier = fn("NotifierFn", "backend.handlers.notifier.handler", timeout=50)
        expiry = fn("ExpiryFn", "backend.handlers.expiry.handler", timeout=300)
        post_confirm = fn("PostConfirmFn", "backend.handlers.post_confirm.handler")

        matcher.add_event_source(sources.SqsEventSource(match_q, batch_size=1, report_batch_item_failures=True))
        notifier.add_event_source(sources.SqsEventSource(notify_q, batch_size=5, report_batch_item_failures=True))

        # ---------- Cognito ----------
        pool = cognito.UserPool(
            self, "Pool", self_sign_up_enabled=True, sign_in_aliases=cognito.SignInAliases(email=True),
            auto_verify=cognito.AutoVerifiedAttrs(email=True),
            standard_attributes=cognito.StandardAttributes(email=cognito.StandardAttribute(required=True, mutable=False)),
            custom_attributes={"requested_role": cognito.StringAttribute(mutable=False, min_len=1, max_len=10)},
            password_policy=cognito.PasswordPolicy(min_length=10, require_lowercase=True, require_uppercase=True,
                                                   require_digits=True, require_symbols=False),
            account_recovery=cognito.AccountRecovery.EMAIL_ONLY, removal_policy=RemovalPolicy.RETAIN,
            lambda_triggers=cognito.UserPoolTriggers(post_confirmation=post_confirm))
        client = pool.add_client(
            "Web",
            auth_flows=cognito.AuthFlow(user_srp=True),
            generate_secret=False,
        )
        for g in ("STUDENT", "FACULTY", "ADMIN"):
            cognito.CfnUserPoolGroup(self, f"G{g}", user_pool_id=pool.user_pool_id, group_name=g)
        api_fn.add_environment("USER_POOL_ID", pool.user_pool_id)
        pool_arn_any = self.format_arn(service="cognito-idp", resource="userpool", resource_name="*")
        post_confirm.add_to_role_policy(iam.PolicyStatement(actions=["cognito-idp:AdminAddUserToGroup"],
                                                            resources=[pool_arn_any]))
        api_fn.add_to_role_policy(iam.PolicyStatement(
            actions=["cognito-idp:AdminAddUserToGroup", "cognito-idp:AdminRemoveUserFromGroup",
                     "cognito-idp:AdminDisableUser", "cognito-idp:AdminEnableUser",
                     "cognito-idp:AdminUserGlobalSignOut"], resources=[pool.user_pool_arn]))

        # ---------- Least-privilege grants ----------
        for f in (api_fn, matcher, notifier, expiry, post_confirm):
            table.grant_read_write_data(f)
        # audit log is write-once: only Put + Query for the API lambda (no Update/Delete => immutable)
        api_fn.add_to_role_policy(iam.PolicyStatement(actions=["dynamodb:PutItem", "dynamodb:Query"],
                                                      resources=[audit.table_arn]))
        bucket.grant_put(api_fn)
        bucket.grant_read(api_fn)
        api_fn.add_to_role_policy(iam.PolicyStatement(
            actions=["s3:DeleteObject"], resources=[bucket.arn_for_objects("*")]))
        bucket.grant_read(matcher)
        api_fn.add_to_role_policy(iam.PolicyStatement(
            actions=["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:AbortMultipartUpload"],
            resources=[drive_bucket.arn_for_objects("*")]))
        match_q.grant_send_messages(api_fn)
        notify_q.grant_send_messages(api_fn)
        notify_q.grant_send_messages(matcher)
        matcher.add_to_role_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel"], resources=["arn:aws:bedrock:*::foundation-model/*",
                                                        f"arn:aws:bedrock:*:{self.account}:inference-profile/*"]))
        notifier.add_to_role_policy(iam.PolicyStatement(actions=["ses:SendEmail"], resources=["*"]))

        # ---------- API Gateway (throttled, Cognito-authorised) ----------
        api = apigw.RestApi(self, "Api", rest_api_name="findit-api",
                            deploy_options=apigw.StageOptions(stage_name="prod", throttling_rate_limit=20,
                                                              throttling_burst_limit=40, metrics_enabled=True),
                            default_cors_preflight_options=apigw.CorsOptions(
                                allow_origins=apigw.Cors.ALL_ORIGINS, allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                                allow_headers=["Authorization", "Content-Type"]))
        auth = apigw.CognitoUserPoolsAuthorizer(self, "Auth", cognito_user_pools=[pool])
        proxy = api.root.add_resource("{proxy+}")
        proxy.add_method("ANY", apigw.LambdaIntegration(api_fn), authorizer=auth,
                         authorization_type=apigw.AuthorizationType.COGNITO)
        # Share tokens are bearer capabilities; expose only their read-only,
        # token-validated endpoints without Cognito. All owner operations stay
        # behind the authenticated proxy above.
        public_share = (api.root.add_resource("drive")
                        .add_resource("shared")
                        .add_resource("{token}"))
        public_integration = apigw.LambdaIntegration(api_fn)
        public_share.add_method("GET", public_integration,
                                authorization_type=apigw.AuthorizationType.NONE)
        public_share.add_resource("preview").add_method(
            "GET", public_integration, authorization_type=apigw.AuthorizationType.NONE)
        public_share.add_resource("download").add_method(
            "GET", public_integration, authorization_type=apigw.AuthorizationType.NONE)
        for code_, name in (("DEFAULT_4XX", "G4"), ("DEFAULT_5XX", "G5")):
            api.add_gateway_response(name, type=apigw.ResponseType.of(code_),
                                     response_headers={"Access-Control-Allow-Origin": "'*'"})

        # ---------- Daily expiry (midnight IST = 18:30 UTC) ----------
        events.Rule(self, "DailyExpiry", schedule=events.Schedule.cron(minute="30", hour="18"),
                    targets=[targets.LambdaFunction(expiry)])

        # FIX: api.url ends with "/" and the frontend does API_URL + "/path" -> "//path" (broken).
        # Output the URL WITHOUT the trailing slash instead.
        api_url = f"https://{api.rest_api_id}.execute-api.{self.region}.{self.url_suffix}/prod"

        for k, v in {"ApiUrl": api_url, "UserPoolId": pool.user_pool_id,
                     "UserPoolClientId": client.user_pool_client_id,
                     "BucketName": bucket.bucket_name, "DriveBucketName": drive_bucket.bucket_name,
                     "TableName": table.table_name,
                     "AuditTableName": audit.table_name}.items():
            cdk.CfnOutput(self, k, value=v)
