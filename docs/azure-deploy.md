# Put it online

Not tested yet: check each step as you go. You have used Azure App Service with GitHub Actions before, and this follows the same path.

**Before you start:** push the project to GitHub and check that `.env` is *not* in the repository.

## Option A: Streamlit Community Cloud (free, quickest)

1. Sign in at https://share.streamlit.io with GitHub.
2. Choose **Create app**, pick the repository, and set the main file to `app.py`.
3. Under **Advanced settings**, choose Python 3.13 and add your key in **Secrets**:
   ```toml
   GROQ_API_KEY = "your key"
   GROQ_MODEL = "openai/gpt-oss-120b"
   ```

Anyone with the link uses your free Groq limit, so leave the key out for a public demo. The app then runs in demo mode.

## Option B: Azure App Service (better for your CV)

1. In the Azure portal, create a **Web App**: Publish = Code, Runtime = Python 3.13, OS = Linux. Check the price of the plan before you confirm. The free plan (F1) has a daily limit on running time.
2. **Settings > Environment variables:** add `GROQ_API_KEY`, `GROQ_MODEL`, and `SCM_DO_BUILD_DURING_DEPLOYMENT` = `true`.
3. **Settings > Configuration > General settings:** turn **Web sockets** on (Streamlit needs them), and set the startup command:
   ```
   python -m streamlit run app.py --server.port 8000 --server.address 0.0.0.0
   ```
4. **Deployment Center:** connect the GitHub repository. Azure adds a workflow file and deploys on every push.
5. Open the site. The first load can take a minute.
6. If it fails, read **Log stream** first.

Delete the resource group when you stop using it, so that it can't cost anything.
