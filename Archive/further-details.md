1) If there is mssql server, use `mssqlpwner` to enumerate it and follow any attack paths. This will likely either be abuse of linked sql servers, or usage of responder on kali to get mssql to authenticate with a responder set up on kali, and capture the NTLM hash for cracking, or usage of mssqlpwner to pass the hash. 

2) If the application has local file inclusion, attempt for remote file inclusion vulnerability. This will be done via spinning up of responder on kali, and using the remote file inclusion vulnerability to query against responder using smb syntax, capturing the NTLMv2 hash and cracking it. 

3) If attempts to perform AD attacks like Resource Based Constrained Delegaton over kali doesn't work, instead opt for usage of Rubeus 