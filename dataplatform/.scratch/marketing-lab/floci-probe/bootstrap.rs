use std::{env, process::Command};

fn curl(args: &[&str]) -> String {
    let output = Command::new("curl").args(args).output().expect("start curl");
    assert!(output.status.success(), "{}", String::from_utf8_lossy(&output.stderr));
    String::from_utf8(output.stdout).expect("UTF-8 response")
}

fn main() {
    let runtime = format!("http://{}/2018-06-01/runtime/invocation", env::var("AWS_LAMBDA_RUNTIME_API").unwrap());
    let database = env::var("PROBE_DYNAMODB").unwrap();
    loop {
        let event = curl(&["-fsi", &format!("{runtime}/next")]);
        let id = event.lines().find_map(|line| {
            let (name, value) = line.split_once(':')?;
            name.eq_ignore_ascii_case("lambda-runtime-aws-request-id").then(|| value.trim())
        }).expect("invocation ID");
        let body = curl(&["-fsS", "--aws-sigv4", "aws:amz:us-east-1:dynamodb", "--user", "test:test",
            "-H", "content-type: application/x-amz-json-1.0", "-H", "x-amz-target: DynamoDB_20120810.UpdateItem",
            "-d", r#"{"TableName":"floci-probe-records","Key":{"id":{"S":"probe"}},"UpdateExpression":"ADD visits :one","ExpressionAttributeValues":{":one":{"N":"1"}},"ReturnValues":"ALL_NEW"}"#, &database]);
        let response = format!(r#"{{"statusCode":200,"body":{body:?}}}"#);
        curl(&["-fsS", "-H", "content-type: application/json", "-d", &response, &format!("{runtime}/{id}/response")]);
    }
}
