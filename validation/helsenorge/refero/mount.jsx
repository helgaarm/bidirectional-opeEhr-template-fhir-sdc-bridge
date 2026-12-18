import React from "react"
import { createRoot } from "react-dom/client"
import { Provider } from "react-redux"
import { Refero, getFormData, store } from "@helsenorge/refero"

let root
const forbid = () => {
  window.unexpectedAction = true
  throw new Error("Unexpected form action")
}

// A fresh Refero store and component tree for every synthetic case.
window.mount = ({ questionnaire, questionnaireResponse, syncQuestionnaireResponse }) => {
  root?.unmount()
  const redux = store()
  window.currentResponse = () => getFormData(redux.getState())?.Content
  root = createRoot(document.getElementById("test"))
  root.render(
    <Provider store={redux}>
      <Refero
        questionnaire={questionnaire}
        questionnaireResponse={questionnaireResponse}
        syncQuestionnaireResponse={syncQuestionnaireResponse}
        authorized
        loginButton={<></>}
        resources={{}}
        submitButtonDisabled
        saveButtonDisabled
        onSave={forbid}
        onSubmit={forbid}
        onCancel={forbid}
        renderCustomActionButtons={() => <></>}
      />
    </Provider>,
  )
}
