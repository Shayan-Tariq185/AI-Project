# Submission exports

The editable deliverables are `AI2002_APEX_Final_Report.docx` and `AI2002_APEX_Presentation.pptx`. The Markdown sources, architecture figure, real dashboard screenshots and five-minute speaking notes are in this directory.

To regenerate the Office files from those sources on Windows, run this from the repository root after setup.

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install python-docx==1.2.0 python-pptx==1.0.2
& $python delivery\export_submission.py
```

For a uv environment, replace the install line with `uv pip install --python $python python-docx==1.2.0 python-pptx==1.0.2`. Pillow comes from the Streamlit dependencies. If the university requires PDF, open the DOCX in Word or LibreOffice Writer and export as PDF. Check pagination and add the required course cover details before uploading.
