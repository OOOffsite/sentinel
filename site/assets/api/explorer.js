import data from './contract.js';
import {fixtureFetch, SCENARIOS} from './fixtures.js';

const scenario = document.querySelector('#scenario');
const description = document.querySelector('#scenario-description');
const receipt = document.querySelector('#fixture-receipt');
const announce = () => {
  description.textContent = SCENARIOS[scenario.value];
  receipt.textContent = 'Scenario selected. Execute an operation below to inspect its synthetic response.';
};
scenario.addEventListener('change', announce);
announce();
document.querySelector('#api-version').textContent = `v${data.spec.info.version}`;
document.querySelector('.skip').addEventListener('click', event => {
  // Swagger owns operation hashes; avoid asking its router to handle a page anchor.
  event.preventDefault();
  const target = document.querySelector('#explorer');
  target.focus({preventScroll: true});
  target.scrollIntoView({block: 'start'});
});

const sandboxFetch = fixtureFetch(() => scenario.value, data, ({scenario: selected, status}) => {
  receipt.textContent = `Synthetic ${selected} response: HTTP ${status}. No network request or receiver write occurred.`;
});

// The pinned ExamplesSelect renders a visible span but does not associate it
// with its select. Use the official component wrapper API, retaining upstream
// selection/state behavior and adding only the missing accessible name.
function AccessibleExamplesPlugin(system) {
  return {wrapComponents: {
    ExamplesSelect: Original => class AccessibleExamples extends Original {
      render() {
        const element = super.render();
        const children = system.React.Children.map(element.props.children, child =>
          system.React.isValidElement(child) && child.type === 'select'
            ? system.React.cloneElement(child, {'aria-label': 'Response example'}) : child);
        return system.React.cloneElement(element, {}, children);
      }
    },
  }};
}

window.SwaggerUIBundle({
  dom_id: '#swagger-ui', spec: data.spec,
  presets: [window.SwaggerUIBundle.presets.apis],
  plugins: [AccessibleExamplesPlugin],
  deepLinking: true, docExpansion: 'list', filter: true,
  defaultModelsExpandDepth: 0, defaultModelExpandDepth: 2,
  displayRequestDuration: false, displayOperationId: false,
  validatorUrl: null, persistAuthorization: false,
  supportedSubmitMethods: ['get', 'post'],
  queryConfigEnabled: false, showMutatedRequest: false,
  requestInterceptor(request) {
    // Swagger Client documents userFetch as its custom asynchronous fetch hook.
    // Do not delegate to the browser's fetch under any condition.
    request.userFetch = sandboxFetch;
    request.credentials = 'omit';
    return request;
  },
});
