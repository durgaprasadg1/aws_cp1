import os
import aws_cdk as cdk
from stacks.findit_stack import FindItStack

app = cdk.App()
FindItStack(app, "FindItStack", env=cdk.Environment(
    account=os.environ.get("CDK_DEFAULT_ACCOUNT"), region=os.environ.get("AWS_REGION", os.environ.get("CDK_DEFAULT_REGION"))))
app.synth()
